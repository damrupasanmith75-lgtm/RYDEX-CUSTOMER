# RYDEX Three Wheel Taxi — MVP

A phone-friendly ride-booking starter with two separate apps and a small admin page, all connected to one Python backend.

- Customer app: `/customer/`
- Driver app: `/driver/`
- Admin dashboard: `/admin/`

## Run locally
1. Install Python 3.10+.
2. In this folder run `python -m venv .venv`, activate it, then `pip install -r requirements.txt`.
3. Run `python app.py`.
4. Open `http://127.0.0.1:5000/customer/`, `/driver/`, and `/admin/`.

For multiple phones on the same Wi-Fi, use the computer's local IP address. For use over the internet, deploy the complete folder to a Python host with HTTPS.

## Configured behavior
- Brand: RYDEX.
- Service areas are entered in Admin Dashboard and then appear in Customer App.
- Admin sets each booking's fare; customer can see it when the booking status is refreshed.
- Customer can select Cash or Online Payment. Online payment is currently a payment-method selection only; no payment gateway is connected.

## Critical production notes
This is a demo/MVP, not ready for public commercial launch. Admin endpoints are currently unauthenticated, driver accounts have no secure login, and there is no verified onboarding, real-time map/navigation, push notifications, payment processor, or production-grade privacy/security. Do not expose this version publicly or enter real customer information. Before launch, implement secure admin/driver/customer authentication and authorization, HTTPS, payment gateway integration, validation, rate limits, audit logs, backups, and local legal/privacy review.


Branding: RYDEX logo asset is included as `logo.png`. Customer, driver and admin headers animate the logo with a subtle floating and glow effect.
