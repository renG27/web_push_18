/* web_push_notify service worker - Odoo 18 Compatible */

self.addEventListener("push", function (event) {
    let data = {};
    try {
        data = event.data ? event.data.json() : {};
    } catch (e) {
        // Fallback jika payload bukan JSON
        data = { 
            title: "Notifikasi Klinik", 
            body: event.data ? event.data.text() : "" 
        };
    }

    const title = data.title || "Notifikasi Baru";
    const options = {
        body: data.body || "",
        icon: data.icon || "/web/static/img/favicon.ico",
        badge: data.badge || data.icon || "/web/static/img/favicon.ico",
        vibrate: [100, 50, 100],
        data: {
            // Memastikan URL selalu absolut atau mengarah ke path yang benar
            url: data.url || self.registration.scope,
            alert_id: data.alert_id
        },
        requireInteraction: true,
        tag: data.alert_id ? `alert-${data.alert_id}` : 'generic-push', // Mencegah tumpukan notif yang sama
        renotify: true
    };

    event.waitUntil(self.registration.showNotification(title, options));
});

self.addEventListener("notificationclick", function (event) {
    event.notification.close();
    
    const payload = event.notification.data || {};
    // Gunakan scope registrasi jika URL tidak didefinisikan
    const targetUrl = payload.url || self.registration.scope;

    event.waitUntil(
        clients.matchAll({ type: "window", includeUncontrolled: true }).then((allClients) => {
            // Cari apakah ada tab Odoo yang sudah terbuka
            for (const client of allClients) {
                const url = new URL(client.url);
                const target = new URL(targetUrl, self.location.origin);

                // Jika sudah ada tab di domain yang sama, fokus dan navigasi
                if (url.origin === target.origin && "focus" in client) {
                    return client.focus().then((focusedClient) => {
                        if (focusedClient.url !== target.href) {
                            return focusedClient.navigate(target.href);
                        }
                    });
                }
            }
            // Jika tidak ada tab terbuka, buka baru
            if (clients.openWindow) {
                return clients.openWindow(targetUrl);
            }
        })
    );
});