"""Developer Intelligence Analytics Export Service (Cycle 5, Issue #63)."""

import csv
import io
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.repository import Repository
from app.models.review import Review
from app.models.review_finding import ReviewFinding


class ExportService:
    def __init__(self, session: AsyncSession):
        self.session = session

    def _build_base_query(
        self,
        organization_id: Optional[str] = None,
        repository_id: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ):
        stmt = (
            select(
                ReviewFinding.id,
                ReviewFinding.file_path,
                ReviewFinding.line_start,
                ReviewFinding.line_end,
                ReviewFinding.severity,
                ReviewFinding.category,
                ReviewFinding.title,
                ReviewFinding.message,
                ReviewFinding.remediation_snippet,
                ReviewFinding.finding_status,
                ReviewFinding.is_resolved,
                ReviewFinding.created_at,
                Repository.name.label("repo_name"),
                Repository.full_name.label("repo_full_name"),
            )
            .join(Repository, ReviewFinding.repository_id == Repository.id)
            .join(Review, ReviewFinding.review_id == Review.id)
        )

        if organization_id:
            stmt = stmt.where(Repository.organization_id == organization_id)
        if repository_id:
            stmt = stmt.where(Repository.id == repository_id)
        if date_from:
            stmt = stmt.where(ReviewFinding.created_at >= date_from)
        if date_to:
            stmt = stmt.where(ReviewFinding.created_at <= date_to)

        return stmt.order_by(desc(ReviewFinding.created_at))

    async def export_findings_csv(
        self,
        organization_id: Optional[str] = None,
        repository_id: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> str:
        stmt = self._build_base_query(organization_id, repository_id, date_from, date_to)
        rows = (await self.session.execute(stmt)).all()

        output = io.StringIO()
        writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)
        writer.writerow([
            "Repository",
            "File Path",
            "Line Start",
            "Line End",
            "Severity",
            "Category",
            "Title",
            "Message",
            "Remediation",
            "Status",
            "Resolved",
            "Detected At",
        ])

        for r in rows:
            writer.writerow([
                r.repo_full_name or r.repo_name,
                r.file_path,
                r.line_start,
                r.line_end,
                r.severity,
                r.category,
                r.title,
                r.message.replace("\n", " ") if r.message else "",
                r.remediation_snippet.replace("\n", " ") if r.remediation_snippet else "",
                r.finding_status,
                "Yes" if r.is_resolved else "No",
                r.created_at.isoformat() if r.created_at else "",
            ])

        return output.getvalue()

    async def export_findings_json(
        self,
        organization_id: Optional[str] = None,
        repository_id: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        stmt = self._build_base_query(organization_id, repository_id, date_from, date_to)
        rows = (await self.session.execute(stmt)).all()

        findings_list = []
        severity_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0}
        resolved_count = 0

        for r in rows:
            sev = (r.severity or "medium").lower()
            if sev in severity_counts:
                severity_counts[sev] += 1
            if r.is_resolved:
                resolved_count += 1

            findings_list.append({
                "repository": r.repo_full_name or r.repo_name,
                "file_path": r.file_path,
                "line_start": r.line_start,
                "line_end": r.line_end,
                "severity": r.severity,
                "category": r.category,
                "title": r.title,
                "message": r.message,
                "remediation_snippet": r.remediation_snippet,
                "finding_status": r.finding_status,
                "is_resolved": r.is_resolved,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            })

        return {
            "report_name": "REVORA Compliance & Security Intelligence Export",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "organization_id": organization_id,
            "repository_id": repository_id,
            "total_findings": len(findings_list),
            "resolved_findings": resolved_count,
            "severity_distribution": severity_counts,
            "findings": findings_list,
        }

    async def export_audit_report_html(
        self,
        organization_id: Optional[str] = None,
        repository_id: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
    ) -> str:
        json_data = await self.export_findings_json(organization_id, repository_id, date_from, date_to)
        sev = json_data["severity_distribution"]
        total = json_data["total_findings"]
        resolved = json_data["resolved_findings"]
        res_rate = f"{(resolved / total * 100):.1f}%" if total > 0 else "100.0%"
        gen_time = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

        rows_html = ""
        for f in json_data["findings"][:100]:  # Cap at top 100 in printable view
            sev_color = {
                "critical": "#dc2626",
                "high": "#ea580c",
                "medium": "#ca8a04",
                "low": "#2563eb",
                "info": "#64748b",
            }.get(f["severity"].lower(), "#64748b")

            rows_html += f"""<tr>
                <td><strong>{f['repository']}</strong><br><small>{f['file_path']}:{f['line_start']}</small></td>
                <td><span style="color:{sev_color};font-weight:600;text-transform:uppercase;">{f['severity']}</span></td>
                <td>{f['category']}</td>
                <td>{f['title']}</td>
                <td>{f['finding_status']}</td>
            </tr>"""

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>REVORA Executive Code Quality & Security Audit Report</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; margin: 40px; color: #1e293b; line-height: 1.5; }}
  .header {{ border-bottom: 2px solid #0f172a; padding-bottom: 16px; margin-bottom: 24px; display: flex; justify-content: space-between; align-items: flex-end; }}
  .title {{ font-size: 24px; font-weight: 700; color: #0f172a; margin: 0; }}
  .meta {{ color: #64748b; font-size: 13px; }}
  .summary-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 32px; }}
  .card {{ border: 1px solid #e2e8f0; border-radius: 8px; padding: 16px; background: #f8fafc; }}
  .card-val {{ font-size: 28px; font-weight: 700; color: #0f172a; margin-top: 4px; }}
  .card-label {{ font-size: 12px; text-transform: uppercase; color: #64748b; font-weight: 600; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 16px; font-size: 13px; }}
  th, td {{ border: 1px solid #e2e8f0; padding: 10px 12px; text-align: left; }}
  th {{ background: #f1f5f9; font-weight: 600; color: #334155; }}
  @media print {{
    body {{ margin: 0; padding: 20px; }}
    .no-print {{ display: none; }}
  }}
</style>
</head>
<body>
  <div class="header">
    <div>
      <h1 class="title">REVORA — Executive Code Security & Quality Audit Report</h1>
      <div class="meta">Compliance Standards: SOC2 Type II &middot; ISO 27001 &middot; OWASP Top 10</div>
    </div>
    <div class="meta" style="text-align:right;">
      Generated: {gen_time}<br>
      Scope: {json_data.get('repository_id') or 'All Organization Repositories'}
    </div>
  </div>

  <div class="summary-grid">
    <div class="card">
      <div class="card-label">Total Findings</div>
      <div class="card-val">{total}</div>
    </div>
    <div class="card">
      <div class="card-label">Critical Vulnerabilities</div>
      <div class="card-val" style="color:#dc2626;">{sev['critical']}</div>
    </div>
    <div class="card">
      <div class="card-label">High Severity Issues</div>
      <div class="card-val" style="color:#ea580c;">{sev['high']}</div>
    </div>
    <div class="card">
      <div class="card-label">Resolution Rate</div>
      <div class="card-val" style="color:#16a34a;">{res_rate}</div>
    </div>
  </div>

  <h2>Findings Detail & Triage Status</h2>
  <table>
    <thead>
      <tr>
        <th style="width:25%;">Repository & Location</th>
        <th style="width:12%;">Severity</th>
        <th style="width:15%;">Category</th>
        <th>Finding Title</th>
        <th style="width:12%;">Status</th>
      </tr>
    </thead>
    <tbody>
      {rows_html if rows_html else '<tr><td colspan="5" style="text-align:center;padding:24px;color:#64748b;">No findings recorded in the specified interval.</td></tr>'}
    </tbody>
  </table>
</body>
</html>"""
