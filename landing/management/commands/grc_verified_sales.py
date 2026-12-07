import csv
from collections import Counter
from datetime import date, datetime, time, timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.db.models import Q

from landing.bootcamp_catalog import BOOTCAMPS_BY_KEY
from landing.models import TravelPayment
from mobile_api.models import BootcampMobileGrant, MobilePayment


class Command(BaseCommand):
    help = 'Export daily counts of Stripe-verified payments without customer or payment identifiers.'

    def add_arguments(self, parser):
        parser.add_argument('--start', type=date.fromisoformat, required=True)
        parser.add_argument('--end', type=date.fromisoformat, required=True)

    def handle(self, *args, **options):
        start, end = options['start'], options['end']
        if start > end or (end - start).days > 366:
            raise CommandError('Choose a valid date range of at most 367 days.')
        zone = timezone.get_default_timezone()
        bounds = [timezone.make_aware(datetime.combine(day, time.min), zone)
                  for day in (start, end + timedelta(days=1))]
        counts = Counter()
        grants = BootcampMobileGrant.objects.filter(
            fulfilled_at__gte=bounds[0], fulfilled_at__lt=bounds[1],
            checkout_session_id__startswith='cs_live_',
        ).filter(Q(product__in=BOOTCAMPS_BY_KEY) | Q(product__startswith='bootcamp:')).exclude(
            payment_intent_id__isnull=True,
        ).exclude(payment_intent_id='')
        for stamp, product in grants.values_list('fulfilled_at', 'product').iterator():
            counts[timezone.localtime(stamp, zone).date(), product] += 1
        for model, product in ((TravelPayment, 'travel_bootcamp'), (MobilePayment, 'mobile_app')):
            payments = model.objects.filter(
                paid_at__gte=bounds[0], paid_at__lt=bounds[1], checkout_session_id__startswith='cs_live_',
            )
            for stamp in payments.values_list('paid_at', flat=True).iterator():
                counts[timezone.localtime(stamp, zone).date(), product] += 1
        writer = csv.writer(self.stdout)
        writer.writerow(['date', 'product', 'verified_paid_checkouts'])
        writer.writerows((day.isoformat(), product, total) for (day, product), total in sorted(counts.items()))
