from django.db import migrations


def backfill_purchaseitem_names(apps, schema_editor):
    """Congela el nombre del producto en las líneas de compra ya existentes."""
    PurchaseItem = apps.get_model('purchases', 'PurchaseItem')

    pendientes = (
        PurchaseItem.objects.filter(product_name='')
        .select_related('product')
        .only('id', 'product__name')
    )
    for item in pendientes.iterator(chunk_size=500):
        item.product_name = item.product.name
        item.save(update_fields=['product_name'])


def reverse_noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('purchases', '0002_purchaseitem_product_name_alter_purchaseitem_product_and_more'),
    ]

    operations = [
        migrations.RunPython(backfill_purchaseitem_names, reverse_noop),
    ]
