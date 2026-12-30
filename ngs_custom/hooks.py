app_name = "ngs_custom"
app_title = "NGS Custom"
app_publisher = "NGS"
app_description = "NGS Customizations"
app_email = "admin@ngs.com.sa"
app_license = "MIT"

# KSA Compliance tax rounding patch. Run it on every request and background job:
# hooks.py itself is not imported by processes that read hooks from the cache.
before_request = ["ngs_custom.ksa_patch.apply_ksa_tax_patch"]
before_job = ["ngs_custom.ksa_patch.apply_ksa_tax_patch"]

# DocType Class
# ---------------
override_doctype_class = {
	"Payment Entry": "ngs_custom.overrides.payment_entry.CustomPaymentEntry",
}

# Installation / migration
# ------------------------
before_install = "ngs_custom.install.before_install"
after_install = "ngs_custom.install.after_install"
before_migrate = "ngs_custom.install.before_migrate"
after_migrate = "ngs_custom.install.after_migrate"
after_sync = "ngs_custom.install.after_sync"
