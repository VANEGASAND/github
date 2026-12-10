// SPDX-License-Identifier: GPL-2.0
#include <linux/io.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

static ssize_t raw_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	void __iomem *reg = dev_get_drvdata(dev);

	return sysfs_emit(buf, "%u\n", readl(reg));
}

static ssize_t raw_store(struct device *dev, struct device_attribute *attr,
			 const char *buf, size_t count)
{
	unsigned int code;
	int err = kstrtouint(buf, 10, &code);

	if (err)
		return err;
	/* P6. Validar los 12 bits y escribir el código en el registro de esta instancia. */
	return -EOPNOTSUPP;
}
static DEVICE_ATTR_RW(raw);

static struct attribute *biofet_attrs[] = { &dev_attr_raw.attr, NULL };
static const struct attribute_group biofet_group = { .attrs = biofet_attrs };

static int biofet_dac_probe(struct platform_device *pdev)
{
	void __iomem *reg = devm_platform_ioremap_resource(pdev, 0);

	if (IS_ERR(reg))
		return PTR_ERR(reg);
	platform_set_drvdata(pdev, reg);
	return devm_device_add_group(&pdev->dev, &biofet_group);
}

static const struct of_device_id biofet_dac_ids[] = {
	{ .compatible = "sea,biofet-dac" },
	{}
};
MODULE_DEVICE_TABLE(of, biofet_dac_ids);

static struct platform_driver biofet_dac_driver = {
	.probe = biofet_dac_probe,
	.driver = { .name = "biofet-dac", .of_match_table = biofet_dac_ids },
};
module_platform_driver(biofet_dac_driver);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("DAC virtual de 12 bits de SEA");
