from django.db import migrations


OLD = "Yangtso Four Labs"
NEW_TITLE = "AI Engineer Intern at Reward360"
NEW_DESCRIPTION = (
    "Joined Reward360 in Bengaluru as an AI Engineer Intern, moving from academic AI work "
    "into production workflows."
)


def rename_internship(apps, schema_editor):
    JourneyEntry = apps.get_model("portfolio", "JourneyEntry")
    JourneyEntry.objects.using(schema_editor.connection.alias).filter(
        title__contains=OLD
    ).update(title=NEW_TITLE, description=NEW_DESCRIPTION)


class Migration(migrations.Migration):
    dependencies = [("portfolio", "0007_contactmessage_spam_flag")]
    operations = [migrations.RunPython(rename_internship, migrations.RunPython.noop)]
