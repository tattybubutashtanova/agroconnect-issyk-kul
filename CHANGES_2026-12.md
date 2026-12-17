# AgroConnect Naryn – December 2026 update

Changes made after the Issyk-Kul field visit (October 2026), based on farmers' feedback.

## 1. Phone-first registration and login
- Sign up needs only **name, phone number and password**. Email, username and address are optional.
- Phone numbers are normalised (`0555 123 456`, `+996 555 123 456`, `555-12-34-56` → `996555123456`); one account per number.
- Log in with **phone number, username or email** (`users/backends.py`).
- Email verification is required only for users who gave an email.
- New profile settings: preferred contact method (WhatsApp / phone / email) and "send order updates to WhatsApp".
- Migration `users/0008` converts existing phone numbers to the new format.

## 2. WhatsApp contact and order notifications (new `notifications` app)
- "WhatsApp" buttons on product and order pages open a chat with a prefilled message (works with any number format).
- Automatic notifications on: new order (farmer + buyer), payment confirmed, order delivered, order cancelled. Messages are written in the recipient's language.
- Delivery order: WhatsApp Cloud API (if `WHATSAPP_*` variables are set) → email → always on the site (bell icon with unread count, `/notifications/`).
- A WhatsApp/email failure never breaks checkout; errors are saved on the notification (visible in admin).
- Farmers can mark an order as **delivered**; buyer or farmer can **cancel** an unpaid order.

## 3. Large-quantity / wholesale listings
- New product fields: region (7 oblasts), village, harvest date, minimum order, wholesale price and "wholesale from" quantity.
- The cart automatically applies the wholesale price when the quantity reaches the threshold; minimum order and stock are checked.
- Products page filters: region, "need at least X", wholesale only, sort by price/quantity.
- The product form suggests the region from the farmer's village.

## 4. Fixes and security
- **The AI API key was hard-coded in `settings.py`. It is removed from the code — rotate the old key and put the new one in `IO_INTELLIGENCE_API_KEY`.**
- `DEBUG` now comes from the environment (defaults to False).
- Image storage: Django 5.2 ignores `DEFAULT_FILE_STORAGE`, so Cloudinary was not actually used. Now configured through `STORAGES` (Cloudinary when its variables are set).
- Farmers with 2+ products in one order got a server error when opening it – fixed.
- Buyers could mark their own order as paid through the API – now only the farmer/staff can.
- Product form crashed when the description was empty – fixed.
- Prices showed "$" in some places – now "сом" everywhere.
- Removed public debug endpoints (`/test-language/`, `/debug-images/`).
- Russian and Kyrgyz translations for all new texts.
- Local development works without PostgreSQL (SQLite fallback).

## Deploying
1. In Railway → Variables add: `IO_INTELLIGENCE_API_KEY` (new key), and optionally `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_TEMPLATE_NAME`. Make sure `DEBUG` is not `True`.
2. Deploy – `railway_postdeploy.sh` runs the migrations.
3. Tests: `python manage.py test users products orders notifications` (30 tests).

## Setting up WhatsApp Cloud API (once)
1. developers.facebook.com → create an app → add the WhatsApp product.
2. Add and verify a business phone number; copy the **Phone number ID** and create a **permanent access token** (System user).
3. Create a message template (category "Utility") with body `{{1}}`, wait for approval, put its name in `WHATSAPP_TEMPLATE_NAME`.
Until this is done, everything works with on-site + email notifications and WhatsApp chat buttons.
