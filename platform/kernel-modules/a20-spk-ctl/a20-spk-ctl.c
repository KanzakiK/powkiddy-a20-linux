// SPDX-License-Identifier: GPL-2.0
/*
 * A20 speaker enable control tied to the TDM_B PCM lifetime.
 *
 * AO2 enables the onboard speaker amplifier and must stay low while idle:
 * the amplifier otherwise turns idle and TDM off-state noise into audible
 * hiss.  AO4 is the active-low headset detect; while headphones are present
 * the speaker path is kept disabled.
 */
#include <linux/gpio/consumer.h>
#include <linux/module.h>
#include <linux/platform_device.h>
#include <linux/spinlock.h>
#include <linux/workqueue.h>
#include <sound/pcm.h>
#include <sound/soc.h>
#include <sound/soc-dai.h>

#define A20_SPK_POLL_MS 100

struct a20_spk_ctl {
	struct device *dev;
	struct gpio_desc *speaker_enable;
	struct gpio_desc *headset_detect;
	struct delayed_work headset_work;
	spinlock_t lock;
	bool active;
	bool headset_present;
	bool output_on;
};

static void a20_spk_apply_locked(struct a20_spk_ctl *priv, bool on)
{
	if (priv->output_on == on)
		return;

	gpiod_set_value(priv->speaker_enable, on);
	priv->output_on = on;
}

static int a20_spk_dai_startup(struct snd_pcm_substream *substream,
			       struct snd_soc_dai *dai)
{
	struct a20_spk_ctl *priv = snd_soc_component_get_drvdata(dai->component);
	unsigned long flags;
	bool present = false;

	if (priv->headset_detect)
		present = gpiod_get_value_cansleep(priv->headset_detect);

	spin_lock_irqsave(&priv->lock, flags);
	priv->headset_present = present;
	spin_unlock_irqrestore(&priv->lock, flags);
	return 0;
}

static int a20_spk_dai_set_fmt(struct snd_soc_dai *dai, unsigned int fmt)
{
	return 0;
}

static int a20_spk_dai_hw_params(struct snd_pcm_substream *substream,
				 struct snd_pcm_hw_params *params,
				 struct snd_soc_dai *dai)
{
	return 0;
}

static void a20_spk_start(struct a20_spk_ctl *priv)
{
	unsigned long flags;

	spin_lock_irqsave(&priv->lock, flags);
	priv->active = true;
	a20_spk_apply_locked(priv, !priv->headset_present);
	spin_unlock_irqrestore(&priv->lock, flags);

	if (priv->headset_detect)
		schedule_delayed_work(&priv->headset_work,
				      msecs_to_jiffies(A20_SPK_POLL_MS));
}

static void a20_spk_stop(struct a20_spk_ctl *priv)
{
	unsigned long flags;

	spin_lock_irqsave(&priv->lock, flags);
	priv->active = false;
	a20_spk_apply_locked(priv, false);
	spin_unlock_irqrestore(&priv->lock, flags);
}

static int a20_spk_dai_trigger(struct snd_pcm_substream *substream, int cmd,
			       struct snd_soc_dai *dai)
{
	struct a20_spk_ctl *priv = snd_soc_component_get_drvdata(dai->component);

	switch (cmd) {
	case SNDRV_PCM_TRIGGER_START:
	case SNDRV_PCM_TRIGGER_RESUME:
	case SNDRV_PCM_TRIGGER_PAUSE_RELEASE:
		a20_spk_start(priv);
		return 0;
	case SNDRV_PCM_TRIGGER_STOP:
	case SNDRV_PCM_TRIGGER_SUSPEND:
	case SNDRV_PCM_TRIGGER_PAUSE_PUSH:
		a20_spk_stop(priv);
		return 0;
	default:
		return 0;
	}
}

static const struct snd_soc_dai_ops a20_spk_dai_ops = {
	.startup = a20_spk_dai_startup,
	.set_fmt = a20_spk_dai_set_fmt,
	.hw_params = a20_spk_dai_hw_params,
	.trigger = a20_spk_dai_trigger,
};

static struct snd_soc_dai_driver a20_spk_dai = {
	.name = "a20-spk-ctl",
	.playback = {
		.stream_name = "Speaker Control Playback",
		.channels_min = 1,
		.channels_max = 8,
		.rates = SNDRV_PCM_RATE_32000 |
			 SNDRV_PCM_RATE_44100 |
			 SNDRV_PCM_RATE_48000 |
			 SNDRV_PCM_RATE_64000 |
			 SNDRV_PCM_RATE_88200 |
			 SNDRV_PCM_RATE_96000 |
			 SNDRV_PCM_RATE_176400 |
			 SNDRV_PCM_RATE_192000,
		.formats = SNDRV_PCM_FMTBIT_S16_LE |
			   SNDRV_PCM_FMTBIT_S24_LE |
			   SNDRV_PCM_FMTBIT_S32_LE,
	},
	.ops = &a20_spk_dai_ops,
};

static const struct snd_soc_component_driver a20_spk_component = {
	.name = "a20-spk-ctl",
};

static void a20_spk_headset_work(struct work_struct *work)
{
	struct a20_spk_ctl *priv =
		container_of(work, struct a20_spk_ctl, headset_work.work);
	unsigned long flags;
	bool active, present;

	spin_lock_irqsave(&priv->lock, flags);
	active = priv->active;
	spin_unlock_irqrestore(&priv->lock, flags);
	if (!active)
		return;

	present = gpiod_get_value_cansleep(priv->headset_detect);

	spin_lock_irqsave(&priv->lock, flags);
	if (priv->active) {
		priv->headset_present = present;
		a20_spk_apply_locked(priv, !present);
	}
	active = priv->active;
	spin_unlock_irqrestore(&priv->lock, flags);

	if (active)
		schedule_delayed_work(&priv->headset_work,
				      msecs_to_jiffies(A20_SPK_POLL_MS));
}

static int a20_spk_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct a20_spk_ctl *priv;
	int ret;

	priv = devm_kzalloc(dev, sizeof(*priv), GFP_KERNEL);
	if (!priv)
		return -ENOMEM;

	priv->dev = dev;
	spin_lock_init(&priv->lock);
	INIT_DELAYED_WORK(&priv->headset_work, a20_spk_headset_work);

	priv->speaker_enable =
		devm_gpiod_get(dev, "speaker-enable", GPIOD_OUT_LOW);
	if (IS_ERR(priv->speaker_enable))
		return dev_err_probe(dev, PTR_ERR(priv->speaker_enable),
				     "failed to get speaker enable GPIO\n");

	priv->headset_detect =
		devm_gpiod_get_optional(dev, "headset-detect", GPIOD_IN);
	if (IS_ERR(priv->headset_detect))
		return dev_err_probe(dev, PTR_ERR(priv->headset_detect),
				     "failed to get headset detect GPIO\n");

	if (priv->headset_detect)
		priv->headset_present =
			gpiod_get_value_cansleep(priv->headset_detect);

	platform_set_drvdata(pdev, priv);

	ret = devm_snd_soc_register_component(dev, &a20_spk_component,
					      &a20_spk_dai, 1);
	if (ret)
		return dev_err_probe(dev, ret,
				     "failed to register ASoC component\n");

	dev_info(dev, "registered (headset_gpio=%s, headset_present=%d)\n",
		 priv->headset_detect ? "yes" : "no", priv->headset_present);
	return 0;
}

static void a20_spk_remove(struct platform_device *pdev)
{
	struct a20_spk_ctl *priv = platform_get_drvdata(pdev);
	unsigned long flags;

	cancel_delayed_work_sync(&priv->headset_work);
	spin_lock_irqsave(&priv->lock, flags);
	priv->active = false;
	a20_spk_apply_locked(priv, false);
	spin_unlock_irqrestore(&priv->lock, flags);
}

static const struct of_device_id a20_spk_of_match[] = {
	{ .compatible = "powkiddy,a20-spk-ctl" },
	{ }
};
MODULE_DEVICE_TABLE(of, a20_spk_of_match);

static struct platform_driver a20_spk_driver = {
	.probe = a20_spk_probe,
	.remove = a20_spk_remove,
	.driver = {
		.name = "a20-spk-ctl",
		.of_match_table = a20_spk_of_match,
	},
};
module_platform_driver(a20_spk_driver);

MODULE_DESCRIPTION("A20 TDM speaker enable and headset isolation control");
MODULE_LICENSE("GPL");
