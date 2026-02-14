# -*- coding: utf-8 -*-
{
    "name": "Web Push Notify",
    "version": "18.0.1.0.0",  # Update ke versi 18
    "category": "Tools",
    "summary": "Browser Web Push notifications (manual call + scheduled + repeat + H-1).",
    "description": """
        Integrasi Web Push untuk sistem antrian dan pengingat klinik. 
        Mendukung VAPID keys, pengulangan otomatis, dan integrasi jadwal.
    """,
    "author": "MH",
    "license": "LGPL-3",
    "depends": [
        "base", 
        "web", 
        "clinic_core" # Tambahkan dependensi modul core Anda jika ada relasi field
    ],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_cron.xml", # Cron sebaiknya diload sebelum view yang mungkin mereferensinya
        "wizard/web_push_send_wizard_views.xml", # Pastikan path folder benar (biasanya di folder wizard)
        "views/web_push_subscription_views.xml",
        "views/web_push_alert_views.xml",
        "views/res_config_settings_views.xml",
        "views/notification_rule_views.xml",
        "views/notification_log_views.xml",
        "views/menu_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "web_push_notify/static/src/js/web_push_client.js",
            # Jika ada CSS khusus untuk dashboard TV/Portal
            # "web_push_notify/static/src/scss/web_push_style.scss", 
        ],
    },
    "application": True,
    "installable": True,
    "auto_install": False,
}