// SPDX-License-Identifier: GPL-2.0-only
/*
 * a20-axp209-psy.c - standard power_supply bridge for Powkiddy A20 (AXP209)
 *
 * The board DT describes the AXP209 as "x-powers,axp209" on the AO I2C bus.
 * The mainline axp20x MFD only instantiates the battery / ac / usb cells when
 * an interrupt line is described in DT.  This board has no IRQ line wired to
 * the PMIC, so axp20x_match_device() falls back to axp_regulator_only_cells and
 * the standard /sys/class/power_supply entries never appear.
 *
 * The MFD driver still exports the full AXP209 register set through its own
 * private "battery"/"ac"/"vbus" sysfs groups.  This module locates the AXP209
 * regmap, reads the very same registers, and registers a normal power_supply
 * device so UPower / LordOS / any standard consumer can see the battery.
 */

#include <linux/module.h>
#include <linux/i2c.h>
#include <linux/regmap.h>
#include <linux/slab.h>
#include <linux/power_supply.h>
#include <linux/mfd/axp20x.h>
#include <linux/moduleparam.h>
#include <linux/delay.h>
#include <linux/jiffies.h>
#include <linux/workqueue.h>

#define A20_AXP209_ADDR		0x34
#define A20_VBUS_INIT_RETRY_MS	3000
#define A20_VBUS_INIT_MAX_TRIES	60

/* AXP209 ADC scaling, matching drivers/mfd/axp20x.c */
#define A20_BATT_V_SCALE	1100	/* uV per LSB */
#define A20_BATT_I_SCALE	500	/* uA per LSB, 13 bit */
#define A20_ACIN_V_SCALE	1700
#define A20_VBUS_V_SCALE	1700

struct a20_axp209 {
	struct device *dev;
	struct regmap *regmap;
	struct power_supply *batt;
	struct power_supply *ac;
	struct delayed_work vbus_init_work;
	unsigned int vbus_init_tries;
};

static struct a20_axp209 *a20_psy;

static bool a20_init_vbus_limit = true;
module_param_named(init_vbus_limit, a20_init_vbus_limit, bool, 0444);
MODULE_PARM_DESC(init_vbus_limit,
		 "Set AXP209 VBUS input current limit to unrestricted");

/*
 * This board ships without a charger driver in the mainline kernel.  Android's
 * yk618 driver raises AXP209 REG30[1:0] from the 500mA power-on limit to the
 * unrestricted setting.  Keep the write limited to those two bits so the
 * existing VHOLD and VBUS path settings are preserved.
 *
 * The I2C controller can return -ETIMEDOUT during early boot on this board.
 * Retry from delayed work until the bus is ready rather than dropping the
 * charger initialization for the whole boot.
 */
static int a20_axp209_init_vbus_limit_once(struct a20_axp209 *axp)
{
	struct regmap *regmap = axp->regmap;
	unsigned int before, after, chrg_ctrl1;
	int ret;

	regcache_drop_region(regmap, AXP20X_VBUS_IPSOUT_MGMT,
			     AXP20X_VBUS_IPSOUT_MGMT);
	ret = regmap_read(regmap, AXP20X_VBUS_IPSOUT_MGMT, &before);
	if (ret)
		return ret;

	regcache_drop_region(regmap, AXP20X_CHRG_CTRL1, AXP20X_CHRG_CTRL1);
	if (regmap_read(regmap, AXP20X_CHRG_CTRL1, &chrg_ctrl1))
		chrg_ctrl1 = 0xffffffff;

	if ((before & 0x03) != 0x03) {
		ret = regmap_write(regmap, AXP20X_VBUS_IPSOUT_MGMT, before | 0x03);
		if (ret)
			return ret;
	}

	regcache_drop_region(regmap, AXP20X_VBUS_IPSOUT_MGMT,
			     AXP20X_VBUS_IPSOUT_MGMT);
	ret = regmap_read(regmap, AXP20X_VBUS_IPSOUT_MGMT, &after);
	if (ret)
		return ret;
	if ((after & 0x03) != 0x03)
		return -EIO;

	pr_info("a20-axp209-psy: REG30 %#x -> %#x after %u tries, REG33=%#x\n",
		before, after, READ_ONCE(axp->vbus_init_tries),
		chrg_ctrl1);

	return 0;
}

static void a20_axp209_vbus_init_work(struct work_struct *work)
{
	struct a20_axp209 *axp = container_of(to_delayed_work(work),
					      struct a20_axp209,
					      vbus_init_work);
	int ret;

	axp->vbus_init_tries++;
	ret = a20_axp209_init_vbus_limit_once(axp);
	if (!ret) {
		power_supply_changed(axp->batt);
		power_supply_changed(axp->ac);
		return;
	}

	if (axp->vbus_init_tries >= A20_VBUS_INIT_MAX_TRIES) {
		pr_warn("a20-axp209-psy: REG30 init failed after %u tries: %d\n",
			axp->vbus_init_tries, ret);
		return;
	}

	if (axp->vbus_init_tries == 1)
		pr_info("a20-axp209-psy: REG30 init deferred: %d, retrying\n",
			ret);

	schedule_delayed_work(&axp->vbus_init_work,
			      msecs_to_jiffies(A20_VBUS_INIT_RETRY_MS));
}

/* Same 3-sample average the MFD uses, for stable readings. */
static int a20_read_avg(struct regmap *regmap, unsigned int reg_h, int width)
{
	long acc = 0;
	int ret, i;

	for (i = 0; i < 3; i++) {
		ret = axp20x_read_variable_width(regmap, reg_h, width);
		if (ret < 0)
			return ret;
		acc += ret;
		msleep(20);
	}

	return (int)(acc / 3);
}

static int a20_batt_get_property(struct power_supply *psy,
				 enum power_supply_property psp,
				 union power_supply_propval *val)
{
	struct a20_axp209 *axp = power_supply_get_drvdata(psy);
	unsigned int reg;
	int ret, v;

	switch (psp) {
	case POWER_SUPPLY_PROP_STATUS:
		ret = regmap_read(axp->regmap, AXP20X_PWR_INPUT_STATUS, &reg);
		if (ret < 0)
			return ret;
		if (reg & BIT(2)) {
			val->intval = POWER_SUPPLY_STATUS_CHARGING;
			break;
		}
		ret = regmap_read(axp->regmap, AXP20X_PWR_OP_MODE, &reg);
		if (ret < 0)
			return ret;
		/* bit 3: battery discharging */
		val->intval = (reg & BIT(3)) ?
			POWER_SUPPLY_STATUS_DISCHARGING :
			POWER_SUPPLY_STATUS_NOT_CHARGING;
		break;
	case POWER_SUPPLY_PROP_PRESENT:
		ret = regmap_read(axp->regmap, AXP20X_PWR_OP_MODE, &reg);
		if (ret < 0)
			return ret;
		val->intval = !!(reg & BIT(5));
		break;
	case POWER_SUPPLY_PROP_CAPACITY:
		ret = regmap_read(axp->regmap, AXP20X_FG_RES, &reg);
		if (ret < 0)
			return ret;
		val->intval = reg & 0x7f;
		break;
	case POWER_SUPPLY_PROP_VOLTAGE_NOW:
		v = a20_read_avg(axp->regmap, AXP20X_BATT_V_H, 12);
		if (v < 0)
			return v;
		val->intval = v * A20_BATT_V_SCALE;
		break;
	case POWER_SUPPLY_PROP_CURRENT_NOW:
		v = a20_read_avg(axp->regmap, AXP20X_BATT_DISCHRG_I_H, 13);
		if (v < 0)
			return v;
		val->intval = v * A20_BATT_I_SCALE;
		break;
	case POWER_SUPPLY_PROP_CHARGE_FULL:
	case POWER_SUPPLY_PROP_ENERGY_FULL:
		/*
		 * AXP209 has no design-capacity register. Report a nominal
		 * 3000 mAh pack so UPower can compute Wh from the fuel-gauge
		 * percentage instead of showing 0 Wh.
		 */
		val->intval = 3000 * 1000;
		break;
	case POWER_SUPPLY_PROP_CHARGE_FULL_DESIGN:
	case POWER_SUPPLY_PROP_ENERGY_FULL_DESIGN:
		val->intval = 3000 * 1000;
		break;
	case POWER_SUPPLY_PROP_TECHNOLOGY:
		val->intval = POWER_SUPPLY_TECHNOLOGY_LION;
		break;
	case POWER_SUPPLY_PROP_SCOPE:
		val->intval = POWER_SUPPLY_SCOPE_SYSTEM;
		break;
	default:
		return -EINVAL;
	}

	return 0;
}

static int a20_ac_get_property(struct power_supply *psy,
			       enum power_supply_property psp,
			       union power_supply_propval *val)
{
	struct a20_axp209 *axp = power_supply_get_drvdata(psy);
	unsigned int reg;
	int ret, v;

	switch (psp) {
	case POWER_SUPPLY_PROP_ONLINE:
		ret = regmap_read(axp->regmap, AXP20X_PWR_INPUT_STATUS, &reg);
		if (ret < 0)
			return ret;
		val->intval = !!(reg & BIT(7));
		break;
	case POWER_SUPPLY_PROP_VOLTAGE_NOW:
		v = a20_read_avg(axp->regmap, AXP20X_ACIN_V_ADC_H, 12);
		if (v < 0)
			return v;
		val->intval = v * A20_ACIN_V_SCALE;
		break;
	default:
		return -EINVAL;
	}

	return 0;
}

static const enum power_supply_property a20_batt_props[] = {
	POWER_SUPPLY_PROP_STATUS,
	POWER_SUPPLY_PROP_PRESENT,
	POWER_SUPPLY_PROP_CAPACITY,
	POWER_SUPPLY_PROP_VOLTAGE_NOW,
	POWER_SUPPLY_PROP_CURRENT_NOW,
	POWER_SUPPLY_PROP_CHARGE_FULL,
	POWER_SUPPLY_PROP_CHARGE_FULL_DESIGN,
	POWER_SUPPLY_PROP_ENERGY_FULL,
	POWER_SUPPLY_PROP_ENERGY_FULL_DESIGN,
	POWER_SUPPLY_PROP_TECHNOLOGY,
	POWER_SUPPLY_PROP_SCOPE,
};

static const enum power_supply_property a20_ac_props[] = {
	POWER_SUPPLY_PROP_ONLINE,
	POWER_SUPPLY_PROP_VOLTAGE_NOW,
};

static const struct power_supply_desc a20_batt_desc = {
	.name			= "axp209-battery",
	.type			= POWER_SUPPLY_TYPE_BATTERY,
	.properties		= a20_batt_props,
	.num_properties		= ARRAY_SIZE(a20_batt_props),
	.get_property		= a20_batt_get_property,
};

static const struct power_supply_desc a20_ac_desc = {
	.name			= "axp209-ac",
	.type			= POWER_SUPPLY_TYPE_MAINS,
	.properties		= a20_ac_props,
	.num_properties		= ARRAY_SIZE(a20_ac_props),
	.get_property		= a20_ac_get_property,
};

struct a20_find_ctx {
	struct device *found;
};

static int a20_find_axp209(struct device *dev, void *data)
{
	struct a20_find_ctx *ctx = data;

	if (!dev->driver)
		return 0;
	if (strcmp(dev->driver->name, "axp20x-i2c") != 0)
		return 0;
	if (!dev_get_drvdata(dev))
		return 0;

	ctx->found = dev;
	return 1;
}

static int __init a20_axp209_psy_init(void)
{
	struct a20_find_ctx ctx = {};
	struct power_supply_config cfg = {};
	struct device *axp_dev;
	int ret;

	i2c_for_each_dev(&ctx, a20_find_axp209);
	axp_dev = ctx.found;
	if (!axp_dev) {
		pr_info("a20-axp209-psy: AXP209 not bound yet, will not register\n");
		return -EPROBE_DEFER;
	}

	a20_psy = kzalloc(sizeof(*a20_psy), GFP_KERNEL);
	if (!a20_psy)
		return -ENOMEM;

	a20_psy->dev = axp_dev;
	a20_psy->regmap = dev_get_regmap(axp_dev, NULL);
	if (!a20_psy->regmap) {
		pr_err("a20-axp209-psy: no regmap on %s\n", dev_name(axp_dev));
		ret = -ENODEV;
		goto err_free;
	}

	INIT_DELAYED_WORK(&a20_psy->vbus_init_work,
			  a20_axp209_vbus_init_work);

	cfg.drv_data = a20_psy;

	a20_psy->batt = power_supply_register(NULL, &a20_batt_desc, &cfg);
	if (IS_ERR(a20_psy->batt)) {
		ret = PTR_ERR(a20_psy->batt);
		pr_err("a20-axp209-psy: battery register failed: %d\n", ret);
		goto err_free;
	}

	a20_psy->ac = power_supply_register(NULL, &a20_ac_desc, &cfg);
	if (IS_ERR(a20_psy->ac)) {
		ret = PTR_ERR(a20_psy->ac);
		pr_err("a20-axp209-psy: ac register failed: %d\n", ret);
		goto err_batt;
	}

	pr_info("a20-axp209-psy: registered axp209-battery and axp209-ac\n");
	if (a20_init_vbus_limit)
		schedule_delayed_work(&a20_psy->vbus_init_work, 0);
	return 0;

err_batt:
	power_supply_unregister(a20_psy->batt);
err_free:
	kfree(a20_psy);
	a20_psy = NULL;
	return ret;
}

static void __exit a20_axp209_psy_exit(void)
{
	if (!a20_psy)
		return;
	cancel_delayed_work_sync(&a20_psy->vbus_init_work);
	power_supply_unregister(a20_psy->ac);
	power_supply_unregister(a20_psy->batt);
	kfree(a20_psy);
	a20_psy = NULL;
}

module_init(a20_axp209_psy_init);
module_exit(a20_axp209_psy_exit);

MODULE_LICENSE("GPL");
MODULE_AUTHOR("A20 bring-up");
MODULE_DESCRIPTION("Standard power_supply bridge for Powkiddy A20 AXP209");
