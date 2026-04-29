from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="sensordata",
            name="blockchain_tx",
            field=models.CharField(blank=True, max_length=66),
        ),
        migrations.AlterField(
            model_name="accessrequest",
            name="blockchain_tx",
            field=models.CharField(blank=True, max_length=66),
        ),
        migrations.AlterField(
            model_name="blockchainlog",
            name="tx_hash",
            field=models.CharField(max_length=66, unique=True),
        ),
    ]
