/** @odoo-module **/

import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { browser } from "@web/core/browser/browser";

/**
 * Konversi kunci VAPID Base64 ke Uint8Array untuk PushManager
 */
function urlBase64ToUint8Array(base64String) {
    if (base64String.includes("BEGIN PUBLIC KEY")) {
        throw new Error("VAPID public key must be URL-safe base64, not PEM format.");
    }
    const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
    const base64 = (base64String + padding).replace(/\-/g, "+").replace(/_/g, "/");
    const rawData = window.atob(base64);
    const outputArray = new Uint8Array(rawData.length);
    for (let i = 0; i < rawData.length; ++i) {
        outputArray[i] = rawData.charCodeAt(i);
    }
    return outputArray;
}

/**
 * Registrasi Service Worker
 */
async function ensureServiceWorker() {
    if (!("serviceWorker" in navigator)) {
        throw new Error(_t("Service Worker not supported in this browser."));
    }
    // Sesuaikan path jika Anda memindahkan sw.js ke root static
    const swUrl = "/web_push_notify/static/src/js/service_worker.js";
    const reg = await navigator.serviceWorker.register(swUrl, { scope: "/" });
    return reg;
}

/**
 * Berlangganan ke Push Service Browser
 */
async function ensurePushSubscription(reg, env) {
    if (!("PushManager" in window)) {
        throw new Error(_t("Push notifications not supported in this browser."));
    }
    const existing = await reg.pushManager.getSubscription();
    if (existing) return existing;

    // Odoo 18: Menggunakan env.services.orm untuk memanggil method di model
    const vapidPublicKey = await env.services.orm.call(
        "web.push.subscription",
        "get_vapid_public_key",
        []
    );

    if (!vapidPublicKey) {
        throw new Error(_t("VAPID public key is not configured in Settings."));
    }

    const applicationServerKey = urlBase64ToUint8Array(vapidPublicKey);
    return await reg.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey,
    });
}

/**
 * Kirim data subscription ke server Odoo
 */
async function registerSubscriptionToServer(sub, env) {
    const json = sub.toJSON();
    const payload = {
        endpoint: json.endpoint,
        keys: json.keys,
        user_agent: navigator.userAgent,
        browser: (browser && browser.name) ? browser.name : "Unknown",
    };
    
    await env.services.orm.call(
        "web.push.subscription",
        "register_from_browser",
        [payload]
    );
}

/**
 * Callback: Enable Notifications
 */
async function enableNotifications(env) {
    try {
        const permission = await Notification.requestPermission();
        if (permission !== "granted") {
            env.services.notification.add(_t("Permission denied. Check browser settings."), { type: "warning" });
            return;
        }
        
        const reg = await ensureServiceWorker();
        const sub = await ensurePushSubscription(reg, env);
        await registerSubscriptionToServer(sub, env);
        
        env.services.notification.add(_t("Notifications enabled successfully."), { type: "success" });
    } catch (e) {
        console.error("Web Push Error:", e);
        env.services.notification.add(_t("Error: ") + (e.message || e), { type: "danger" });
    }
}

/**
 * Callback: Disable Notifications
 */
async function disableNotifications(env) {
    try {
        const regs = await navigator.serviceWorker.getRegistrations();
        let unsubscribed = false;
        
        for (const reg of regs) {
            const sub = await reg.pushManager.getSubscription();
            if (sub) {
                const endpoint = sub.endpoint;
                await env.services.orm.call(
                    "web.push.subscription",
                    "deactivate_current_browser",
                    [endpoint]
                );
                await sub.unsubscribe();
                unsubscribed = true;
            }
        }
        
        const msg = unsubscribed ? _t("Notifications disabled.") : _t("No active subscription found.");
        env.services.notification.add(msg, { type: "info" });
    } catch (e) {
        env.services.notification.add(_t("Error deactivating: ") + (e.message || e), { type: "danger" });
    }
}

// Registrasi ke User Menu (Pojok Kanan Atas)
registry.category("user_menuitems").add("web_push_notify_enable", {
    description: _t("Enable Notifications"),
    sequence: 80,
    callback: (env) => enableNotifications(env),
});

registry.category("user_menuitems").add("web_push_notify_disable", {
    description: _t("Disable Notifications"),
    sequence: 81,
    callback: (env) => disableNotifications(env),
});