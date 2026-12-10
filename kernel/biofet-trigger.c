// SPDX-License-Identifier: GPL-2.0
#include <linux/io.h>
#include <linux/iopoll.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/of.h>
#include <linux/platform_device.h>

struct trigger {
	void __iomem *base;
	struct mutex mutex;
};

static ssize_t raw_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	struct trigger *ctl = dev_get_drvdata(dev);

	return sysfs_emit(buf, "%u\n", readl(ctl->base + 4));
}

static ssize_t raw_store(struct device *dev, struct device_attribute *attr,
			 const char *buf, size_t count)
{
	struct trigger *ctl = dev_get_drvdata(dev);
	u32 seq, done;
	int err;

	if (!sysfs_streq(buf, "1"))
		return -EINVAL;
	mutex_lock(&ctl->mutex);
	seq = readl(ctl->base) + 1;
	writel(seq, ctl->base);
	err = readl_poll_timeout(ctl->base + 4, done, done == seq, 100, 2000000);
	mutex_unlock(&ctl->mutex);
	if (err)
		return err;
	return count;
}
static DEVICE_ATTR_RW(raw);
static struct attribute *trigger_attrs[] = { &dev_attr_raw.attr, NULL };
static const struct attribute_group trigger_group = { .attrs = trigger_attrs };

static int trigger_probe(struct platform_device *pdev)
{
	struct trigger *ctl = devm_kzalloc(&pdev->dev, sizeof(*ctl), GFP_KERNEL);

	if (!ctl)
		return -ENOMEM;
	ctl->base = devm_platform_ioremap_resource(pdev, 0);
	if (IS_ERR(ctl->base))
		return PTR_ERR(ctl->base);
	mutex_init(&ctl->mutex);
	platform_set_drvdata(pdev, ctl);
	return devm_device_add_group(&pdev->dev, &trigger_group);
}

static const struct of_device_id trigger_ids[] = {
	{ .compatible = "sea,biofet-trigger" }, {}
};
MODULE_DEVICE_TABLE(of, trigger_ids);

static struct platform_driver trigger_driver = {
	.probe = trigger_probe,
	.driver = { .name = "biofet-trigger", .of_match_table = trigger_ids },
};
module_platform_driver(trigger_driver);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Disparo sincronizado del banco de pruebas SEA");
