// SPDX-License-Identifier: GPL-2.0
#include <linux/io.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

static ssize_t raw_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	/* P6. Recuperar la base de esta instancia y devolver el registro en decimal. */
	return -EOPNOTSUPP;
}
static DEVICE_ATTR_RO(raw);

static struct attribute *biofet_attrs[] = { &dev_attr_raw.attr, NULL };
static const struct attribute_group biofet_group = { .attrs = biofet_attrs };

static int biofet_adc_probe(struct platform_device *pdev)
{
	void __iomem *reg = devm_platform_ioremap_resource(pdev, 0);

	if (IS_ERR(reg))
		return PTR_ERR(reg);
	/* P6. Asociar la base mapeada con esta instancia antes de publicar raw. */
	return devm_device_add_group(&pdev->dev, &biofet_group);
}

static const struct of_device_id biofet_adc_ids[] = {
	{ .compatible = "sea,biofet-adc" },
	{}
};
MODULE_DEVICE_TABLE(of, biofet_adc_ids);

static struct platform_driver biofet_adc_driver = {
	.probe = biofet_adc_probe,
	.driver = { .name = "biofet-adc", .of_match_table = biofet_adc_ids },
};
module_platform_driver(biofet_adc_driver);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Entrada ADC virtual de SEA");
