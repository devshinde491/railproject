import razorpay
import stripe
from django.conf import settings

class PaymentGateway:
    @staticmethod
    def get_gateway(gateway_name):
        if gateway_name == 'razorpay':
            return RazorpayGateway()
        elif gateway_name == 'stripe':
            return StripeGateway()
        raise ValueError(f"Unsupported payment gateway: {gateway_name}")

class RazorpayGateway:
    def __init__(self):
        self.client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))

    def create_order(self, amount, currency='INR'):
        return self.client.order.create({
            'amount': int(amount * 100),
            'currency': currency,
            'payment_capture': '1',
        })

    def verify_payment(self, order_id, payment_id, signature):
        return self.client.utility.verify_payment_signature({
            'razorpay_order_id': order_id,
            'razorpay_payment_id': payment_id,
            'razorpay_signature': signature,
        })

class StripeGateway:
    def __init__(self):
        stripe.api_key = settings.STRIPE_SECRET_KEY

    def create_payment_intent(self, amount, currency='INR'):
        return stripe.PaymentIntent.create(
            amount=int(amount * 100),
            currency=currency,
        )

    def confirm_payment(self, intent_id):
        intent = stripe.PaymentIntent.retrieve(intent_id)
        return {'success': intent.status == 'succeeded', 'status': intent.status}
