EDGEOS_ML_WHEELS_VERSION = 2.14.0
EDGEOS_ML_WHEELS_SOURCE =
EDGEOS_ML_WHEELS_DEPENDENCIES = python3
EDGEOS_ML_WHEELS_LICENSE = Apache-2.0, BSD-3-Clause, HPND, others

define EDGEOS_ML_WHEELS_BUILD_CMDS
	python3 $(BR2_EXTERNAL_EDGEOS_PATH)/scripts/install_ml_wheels.py \
		$(DL_DIR)/edgeos-wheels $(@D)/site
endef

define EDGEOS_ML_WHEELS_INSTALL_TARGET_CMDS
	mkdir -p $(TARGET_DIR)/usr/lib/python3.11/site-packages
	cp -a $(@D)/site/. $(TARGET_DIR)/usr/lib/python3.11/site-packages/
endef

$(eval $(generic-package))
