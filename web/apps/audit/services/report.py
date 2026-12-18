# Informe PDF de la bitácora (RF-09): reúne los registros filtrados, arma el
# resumen y deja constancia de la descarga en la propia bitácora.

import json
from collections import Counter

from django.utils import timezone

from apps.audit.catalog import action_label, action_tone
from apps.audit.reports.audit_pdf import AuditReport, ReportRow, build_audit_pdf
from apps.audit.repositories import AuditLogRepository
from core.interfaces import AuditEntry, AuditLogger
from core.modules import Module

from .changes import entry_detail

MAX_ROWS = 5000
TOP = 8


class AuditReportService:
    def __init__(self, repository: AuditLogRepository, audit: AuditLogger):
        self.repository = repository
        self.audit = audit

    def build(self, admin, criteria: dict, period: str, filters: list[tuple[str, str]]) -> bytes:
        entries = self.repository.search(**criteria)
        total = entries.count()
        rows = list(entries[:MAX_ROWS])
        now = timezone.localtime()
        modules = Counter(e.module_label for e in rows)
        actions = Counter(action_label(e.action) for e in rows)
        users = Counter(e.user_email or "Sistema" for e in rows)
        days = {timezone.localtime(e.created_at).date() for e in rows}
        report = AuditReport(
            period=period,
            filters=filters,
            generated_by=admin.email,
            generated_at=f"Generado el {now:%d/%m/%Y a las %H:%M}",
            rows=[self._row(e) for e in rows],
            stats=[
                ("Acciones registradas", f"{total:,}".replace(",", ".")),
                ("Usuarios con actividad", str(len(users))),
                ("Módulos con actividad", str(len(modules))),
                ("Días con actividad", str(len(days))),
            ],
            by_module=modules.most_common(TOP),
            by_action=actions.most_common(TOP),
            by_user=users.most_common(TOP),
            truncated=max(total - MAX_ROWS, 0),
        )
        content = build_audit_pdf(report)
        details = {"Periodo": period, **dict(filters), "Registros": total}
        self.audit.log(
            AuditEntry(
                admin.pk,
                Module.AUDIT,
                "exportar_bitacora",
                "bitacora",
                None,
                None,
                json.dumps(details, ensure_ascii=False),
            )
        )
        return content

    @staticmethod
    def _row(entry) -> ReportRow:
        return ReportRow(
            created_at=f"{timezone.localtime(entry.created_at):%d/%m/%Y %H:%M}",
            user=entry.user_email or "Sistema",
            module=entry.module_label,
            action=action_label(entry.action),
            tone=action_tone(entry.action),
            detail=entry_detail(entry),
            ip=entry.ip_address or "—",
        )
