from django.db import migrations


def seed(apps, schema_editor):
    Topic = apps.get_model("club", "ResourceTopic")
    for es, gl, en in [
        ("Antenas", "Antenas", "Antennas"), ("APRS", "APRS", "APRS"),
        ("Comunicaciones digitales", "Comunicacións dixitais", "Digital communications"),
        ("CW", "CW", "CW"), ("Electrónica", "Electrónica", "Electronics"),
        ("Formación", "Formación", "Training"), ("Propagación", "Propagación", "Propagation"),
        ("Satélites", "Satélites", "Satellites"), ("SDR", "SDR", "SDR"),
        ("VHF/UHF", "VHF/UHF", "VHF/UHF"),
    ]:
        Topic.objects.using(schema_editor.connection.alias).get_or_create(
            name=es, defaults={"name_gl": gl, "name_en": en})


class Migration(migrations.Migration):
    dependencies = [("club", "0008_resourcetopic_resource")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
