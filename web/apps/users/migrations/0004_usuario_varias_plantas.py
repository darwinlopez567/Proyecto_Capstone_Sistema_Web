# Un usuario puede trabajar con varias plantas: la planta única pasa a la tabla usuario_planta.

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def copy_plants(apps, schema_editor):
    User = apps.get_model("users", "User")
    UserPlant = apps.get_model("users", "UserPlant")
    UserPlant.objects.bulk_create(
        UserPlant(user_id=user_id, plant_id=plant_id)
        for user_id, plant_id in User.objects.filter(plant_id__isnull=False).values_list("pk", "plant_id")
    )


def restore_plant(apps, schema_editor):
    User = apps.get_model("users", "User")
    UserPlant = apps.get_model("users", "UserPlant")
    for row in UserPlant.objects.order_by("plant_id"):
        User.objects.filter(pk=row.user_id, plant_id__isnull=True).update(plant_id=row.plant_id)


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0003_catalogos"),
        ("users", "0003_modulepermission"),
    ]

    operations = [
        migrations.CreateModel(
            name="UserPlant",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "plant",
                    models.ForeignKey(
                        db_constraint=False,
                        on_delete=django.db.models.deletion.DO_NOTHING,
                        related_name="+",
                        to="core.plant",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={"db_table": "usuario_planta"},
        ),
        migrations.AddConstraint(
            model_name="userplant",
            constraint=models.UniqueConstraint(fields=("user", "plant"), name="uq_usuario_planta"),
        ),
        migrations.AddField(
            model_name="user",
            name="plants",
            field=models.ManyToManyField(
                blank=True,
                related_name="+",
                through="users.UserPlant",
                to="core.plant",
                verbose_name="plantas",
            ),
        ),
        migrations.RunPython(copy_plants, restore_plant),
        migrations.RemoveField(model_name="user", name="plant_id"),
    ]
