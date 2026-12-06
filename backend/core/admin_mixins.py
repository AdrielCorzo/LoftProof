"""Comportamiento común del panel: cada cambio queda sellado en el registro encadenado,
y las listas están pensadas para tablas con millones de filas."""
from django.core.paginator import Paginator
from django.db import connection
from django.utils.functional import cached_property

from ledger.services import append


class EstimatedCountPaginator(Paginator):
    """Con tablas enormes y sin filtros, usa la estimación de PostgreSQL en vez de COUNT(*)."""

    ESTIMATE_ABOVE = 100_000

    @cached_property
    def count(self):
        qs = self.object_list
        query = getattr(qs, "query", None)
        if query is not None and not query.where:
            with connection.cursor() as cursor:
                cursor.execute("SELECT reltuples::bigint FROM pg_class WHERE oid = %s::regclass", [qs.model._meta.db_table])
                row = cursor.fetchone()
            if row and row[0] is not None and row[0] > self.ESTIMATE_ABOVE:
                return int(row[0])
        return super().count


class LargeTableAdminMixin:
    paginator = EstimatedCountPaginator
    list_per_page = 50
    # Evita el COUNT(*) de toda la tabla en cada búsqueda (lento con millones de filas).
    show_full_result_count = False


class LedgerAdminMixin(LargeTableAdminMixin):
    """Registra en el registro encadenado cada alta, cambio y borrado hecho desde el panel."""

    def _ledger(self, request, action, obj, summary, data=None):
        append(
            action=action,
            actor=request.user,
            object_type=obj._meta.label,
            object_id=str(obj.pk),
            summary=summary,
            data=data or {},
        )

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if change:
            fields = sorted(form.changed_data) if form else []
            if fields:
                self._ledger(
                    request,
                    "admin.change",
                    obj,
                    f"Admin modificó {obj._meta.verbose_name} «{obj}»: {', '.join(fields)}",
                    {"fields": fields},
                )
        else:
            self._ledger(request, "admin.create", obj, f"Admin creó {obj._meta.verbose_name} «{obj}»")

    def delete_model(self, request, obj):
        self._ledger(request, "admin.delete", obj, f"Admin borró {obj._meta.verbose_name} «{obj}»")
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        for obj in queryset:
            self._ledger(request, "admin.delete", obj, f"Admin borró {obj._meta.verbose_name} «{obj}»")
        super().delete_queryset(request, queryset)
