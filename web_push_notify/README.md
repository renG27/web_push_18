# Web Push Notify (Odoo 16 Community)

## What you get
- **Manual call** (wizard) with optional repeat
- **Scheduled notifications** (create alert with type=scheduled, then Set Pending)
- **Cron** every minute: sends pending alerts
- **Browser subscription** via User Menu:
  - Enable Notifications
  - Disable Notifications

## IMPORTANT dependencies
- Install python library in Odoo environment: `pip install pywebpush`

## VAPID
- Browser subscribe requires VAPID **public key in URL-safe base64**, not PEM.
- Private key can be PEM for pywebpush.

## Quick test
1) Settings → Web Push Notification: fill VAPID keys.
2) Login as user → click user menu → Enable Notifications.
3) Admin → Web Push → Send Manual Call → choose user → Send.
