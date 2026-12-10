KIT ?= /opt/sea/arm/kit
KDIR ?= $(KIT)/sdk
CROSS_COMPILE ?= aarch64-linux-gnu-
BUILD := $(CURDIR)/build
SOURCES := biofet-adc.c biofet-dac.c biofet-trigger.c Kbuild
.PHONY: all modulos dt limpio
all: modulos dt

modulos: $(addprefix $(BUILD)/,$(SOURCES))
	$(MAKE) -C "$(KDIR)" ARCH=arm64 CROSS_COMPILE="$(CROSS_COMPILE)" M="$(BUILD)" modules

dt: $(BUILD)/biofet.dtb

$(BUILD)/biofet.dtb: biofet.dts $(KIT)/fabrica.dtb | $(BUILD)
	dtc -@ -I dts -O dtb -o "$(BUILD)/biofet.dtbo" "$<"
	fdtoverlay -i "$(KIT)/fabrica.dtb" -o "$@" "$(BUILD)/biofet.dtbo"

$(BUILD)/%: % | $(BUILD)
	cp "$<" "$@"

$(BUILD):
	mkdir -p "$@"

limpio:
	$(RM) -r "$(BUILD)"
