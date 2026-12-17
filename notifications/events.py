# notifications/events.py
"""Order lifecycle notifications. Each message is written in the recipient's language."""

from django.urls import reverse
from django.utils import translation
from django.utils.translation import gettext as _

from users.phone import format_phone

from .services import notify


def _order_link(order, lang):
    with translation.override(lang):
        return reverse('frontend:order_detail', args=[order.id])


def _farmers(order):
    farmers = {}
    for item in order.items.select_related('product__farmer'):
        if item.product and item.product.farmer_id:
            farmers.setdefault(item.product.farmer_id, (item.product.farmer, []))[1].append(item)
    return farmers.values()


def _lang(user):
    return getattr(user, 'language', None) or 'ru'


def order_placed(order):
    buyer = order.buyer
    for farmer, items in _farmers(order):
        lang = _lang(farmer)
        with translation.override(lang):
            lines = ', '.join(f'{i.product_name} × {i.quantity}' for i in items)
            msg = _('New order #{id} on AgroConnect: {items}. Buyer: {buyer}, phone {phone}. Delivery: {address}.').format(
                id=order.id, items=lines, buyer=buyer.get_full_name() or buyer.username,
                phone=format_phone(order.contact_phone) or buyer.phone_display, address=order.delivery_address or '-',
            )
        notify(farmer, msg, _order_link(order, lang))

    lang = _lang(buyer)
    with translation.override(lang):
        msg = _('Your order #{id} has been sent to the farmer(s). Total: {total} som. They will contact you soon.').format(
            id=order.id, total=order.get_final_total(),
        )
    notify(buyer, msg, _order_link(order, lang))


def order_paid(order):
    for farmer, items in _farmers(order):
        lang = _lang(farmer)
        with translation.override(lang):
            msg = _('Payment for order #{id} is confirmed. Please prepare the products for delivery.').format(id=order.id)
        notify(farmer, msg, _order_link(order, lang))
    lang = _lang(order.buyer)
    with translation.override(lang):
        msg = _('Payment for your order #{id} is confirmed. Thank you!').format(id=order.id)
    notify(order.buyer, msg, _order_link(order, lang))


def order_completed(order):
    lang = _lang(order.buyer)
    with translation.override(lang):
        msg = _('Your order #{id} is marked as delivered. Thank you for buying directly from farmers!').format(id=order.id)
    notify(order.buyer, msg, _order_link(order, lang))


def order_cancelled(order, by_user):
    recipients = [f for f, _items in _farmers(order)] + [order.buyer]
    for user in recipients:
        if user.pk == by_user.pk:
            continue
        lang = _lang(user)
        with translation.override(lang):
            msg = _('Order #{id} was cancelled.').format(id=order.id)
        notify(user, msg, _order_link(order, lang))
