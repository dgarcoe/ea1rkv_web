from django.db import migrations


def update_notice(apps, schema_editor):
    model = apps.get_model("members", "MembershipSettings")
    model.objects.using(schema_editor.connection.alias).update(
        privacy_notice=model._meta.get_field("privacy_notice").default)


class Migration(migrations.Migration):
    dependencies = [("members", "0006_membershipapplication_address_and_more")]
    operations = [migrations.RunPython(update_notice, migrations.RunPython.noop)]
