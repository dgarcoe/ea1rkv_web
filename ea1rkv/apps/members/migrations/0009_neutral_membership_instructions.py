from django.db import migrations, models

OLD = {'es': 'Completa tu solicitud. Te enviaremos un correo para confirmar tu dirección antes de avisar al club. La confirmación del correo no implica la admisión automática.', 'gl': 'Completa a túa solicitude. Enviarémosche un correo para confirmar o teu enderezo antes de avisar ao club. A confirmación do correo non implica a admisión automática.', 'en': 'Complete your application. We will email you to verify your address before notifying the club. Email verification does not mean automatic admission.'}
NEW = {'es': 'Completa tu solicitud para que la revise el radioclub. El envío no implica la admisión automática.', 'gl': 'Completa a túa solicitude para que a revise o radioclub. O envío non implica a admisión automática.', 'en': 'Complete your application for the radio club to review. Submission does not mean automatic admission.'}

def update_defaults(apps, schema_editor):
    Settings = apps.get_model("members", "MembershipSettings")
    for language, previous in OLD.items():
        field = "instructions_" + language
        Settings.objects.using(schema_editor.connection.alias).filter(**{field: previous}).update(**{field: NEW[language]})

class Migration(migrations.Migration):
    dependencies = [("members", "0008_membershipsettings_directory_label_en_and_more")]
    operations = [migrations.RunPython(update_defaults, migrations.RunPython.noop)] + [
        migrations.AlterField(model_name="membershipsettings", name="instructions_" + language,
                              field=models.TextField("Instrucciones", default=value))
        for language, value in NEW.items()
    ]
