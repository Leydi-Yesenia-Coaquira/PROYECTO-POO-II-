from django.db import migrations


def backfill_saleitem_snapshots(apps, schema_editor):
    """Congela nombre, SKU y costo en las líneas de venta ya existentes."""
    SaleItem = apps.get_model('sales', 'SaleItem')

    pendientes = (
        SaleItem.objects.filter(product_name='')
        .select_related('product')
        .only('id', 'product__name', 'product__sku', 'product__purchase_price')
    )
    for item in pendientes.iterator(chunk_size=500):
        item.product_name = item.product.name
        item.product_sku = item.product.sku
        item.unit_cost = item.product.purchase_price
        item.save(update_fields=['product_name', 'product_sku', 'unit_cost'])


def reverse_noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('sales', '0003_saleitem_product_name_saleitem_product_sku_and_more'),
    ]

    operations = [
        migrations.RunPython(backfill_saleitem_snapshots, reverse_noop),
    ]
