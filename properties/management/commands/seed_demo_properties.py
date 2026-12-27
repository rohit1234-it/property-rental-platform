import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from properties.models.property import Property

DEMO_PROPERTIES = [
    ("Sunny 2 BHK near Baner Park", "Baner, Pune", 2, 2, 24000, 60000,
     "Bright flat with a private garden right next to Baner Park. Quiet, green and good for families."),
    ("Student-friendly 1 RK in Katraj", "Katraj, Pune", 1, 1, 6500, 13000,
     "Compact budget-friendly room for students, a short walk from Bharati Vidyapeeth."),
    ("Ground-floor 1 BHK in Dhankawadi", "Dhankawadi, Pune", 1, 1, 9000, 18000,
     "Ground-floor flat near a bus stop, easy access and suitable for elderly residents."),
    ("Spacious 2 BHK in Kothrud", "Kothrud, Pune", 2, 2, 21000, 50000,
     "Flat on a calm street with a children's play area inside the society."),
    ("Commuter studio near Pune Station", "Shivajinagar, Pune", 1, 1, 12000, 24000,
     "Studio close to the railway station, ideal for daily commuters."),
    ("Premium 3 BHK in Hinjewadi", "Hinjewadi, Pune", 3, 3, 34000, 90000,
     "Spacious flat ten minutes from the IT parks, with covered parking and a clubhouse."),
]


class Command(BaseCommand):
    help = "Create sample properties when the database has none."

    def handle(self, *args, **options):
        if Property.objects.exists():
            self.stdout.write("Properties already exist. Skipping demo data.")
            return

        User = get_user_model()
        owner = (
            User.objects.filter(username=os.environ.get("DEPLOY_ADMIN_USERNAME", "")).first()
            or User.objects.filter(is_superuser=True).first()
            or User.objects.first()
        )
        if owner is None:
            self.stdout.write("No user found. Skipping demo data.")
            return

        for name, address, bedrooms, bathrooms, rent, deposit, description in DEMO_PROPERTIES:
            Property.objects.create(
                owner=owner,
                property_name=name,
                property_type="flat",
                address=address,
                city="Pune",
                state="Maharashtra",
                rent=rent,
                deposit=deposit,
                bedrooms=bedrooms,
                bathrooms=bathrooms,
                description=description,
                is_available=True,
            )
        self.stdout.write(self.style.SUCCESS(f"Created {len(DEMO_PROPERTIES)} demo properties."))