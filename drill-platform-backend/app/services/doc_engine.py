import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor
from docxtpl import DocxTemplate

from app.core.config import get_settings

settings = get_settings()


class DocEngine:
    """
    基于 docxtpl (Jinja2 Word 模板) + LibreOffice 无头渲染引擎：
    - 自动预置标准《网络安全应急演练实施方案》与《应急演练总结复盘报告》.docx 母版
    - 支持上传自定义含 {{variable}} 占位符的 .docx 模板并自动提取变量清单
    - 秒级渲染客户专属 .docx 并转换 .pdf
    """

    def __init__(self) -> None:
        self.base_dir = Path(settings.STORAGE_DIR)
        self.tpl_dir = self.base_dir / "templates"
        self.out_dir = self.base_dir / "outputs"
        self.tpl_dir.mkdir(parents=True, exist_ok=True)
        self.out_dir.mkdir(parents=True, exist_ok=True)

    def ensure_default_templates(self) -> Path:
        default_plan_tpl = self.tpl_dir / "standard_drill_plan_template.docx"
        if not default_plan_tpl.exists():
            self._build_standard_plan_template(default_plan_tpl)
        default_report_tpl = self.tpl_dir / "standard_drill_report_template.docx"
        if not default_report_tpl.exists():
            self._build_standard_report_template(default_report_tpl)
        return default_plan_tpl

    def _build_standard_plan_template(self, target_path: Path) -> None:
        doc = Document()
        title_p = doc.add_heading("", level=0)
        title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = title_p.add_run("{{ customer_name }}\n网络安全事件应急演练实施方案")
        run.font.size = Pt(20)
        run.font.bold = True
        run.font.color.rgb = RGBColor(0x1E, 0x3A, 0x8A)

        meta_p = doc.add_paragraph()
        meta_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        meta_p.add_run("方案版本：{{ version_no }}    |    演练日期：{{ drill_date }}    |    总指挥/导调：{{ director_name }}")

        doc.add_heading("一、 演练背景与总体目标", level=1)
        doc.add_paragraph(
            "为切实检验 {{ customer_name }}（所属行业：{{ industry }}）应对突发网络安全事件的监测预警、"
            "应急响应、协同处置与业务快速恢复能力，依据《中华人民共和国网络安全法》《数据安全法》及行业主管部门应急演练规范，"
            "依托“便携式网络安全应急演练一体机（离线受控演练箱）”组织开展本次《{{ scenario_title }}》实战应急演练。"
        )

        doc.add_heading("二、 演练组织机构与参演分工", level=1)
        table = doc.add_table(rows=5, cols=2)
        table.style = "Table Grid"
        rows_data = [
            ("客户单位名称", "{{ customer_name }}"),
            ("演练总指挥 / 导调组长", "{{ director_name }}"),
            ("参演监测与处置团队", "{{ participants }}"),
            ("应急联络人及电话", "{{ emergency_contact }}"),
            ("计划演练时间窗口", "{{ drill_date }}（受控倒计时上限：{{ ttl_minutes }} 分钟）"),
        ]
        for idx, (k, v) in enumerate(rows_data):
            table.rows[idx].cells[0].text = k
            table.rows[idx].cells[1].text = v

        doc.add_heading("三、 演练网络边界与三级安全熔断措施", level=1)
        doc.add_paragraph("1. 演练目标与范围说明：{{ drill_scope }}")
        doc.add_paragraph("2. 受控测试目标地址（白名单）：{{ target_ip }}（VLAN：{{ vlan_id }}）")
        doc.add_paragraph(
            "3. 安全兜底保障：演练箱采用盒内 SDN 隔离网桥承载高危模拟环境；外接红口（ETH1）启用宿主机内核级 "
            "nftables 白名单过滤、10Mbps 端口硬件限流、TTL 到期自动断口及导调台毫秒级物理硬熔断机制，确保客户生产网零越界风险。"
        )

        doc.add_heading("四、 演练科目与标准处置流程", level=1)
        doc.add_paragraph("演练科目：{{ scenario_title }}")
        doc.add_paragraph("标准实施阶段：{{ scenario_steps_summary }}")

        doc.add_heading("五、 客户授权签署确认", level=1)
        doc.add_paragraph("客户单位授权代表签字（盖章）：____________________        日期：{{ drill_date }}")
        doc.add_paragraph("技术支撑团队负责人签字：____________________              日期：{{ drill_date }}")

        doc.save(str(target_path))

    def _build_standard_report_template(self, target_path: Path) -> None:
        doc = Document()
        h = doc.add_heading("{{ customer_name }} 网络安全应急演练总结复盘报告", level=0)
        h.alignment = WD_ALIGN_PARAGRAPH.CENTER
        doc.add_heading("一、 演练概况", level=1)
        doc.add_paragraph("演练任务名称：{{ task_name }}    |    演练科目：{{ scenario_title }}")
        doc.add_paragraph("演练执行时间：{{ drill_date }}    |    演练状态：{{ status }}")
        doc.add_heading("二、 应急处置时间线复盘记录", level=1)
        doc.add_paragraph("{{ timeline_summary }}")
        doc.add_heading("三、 总结评估与整改加固建议", level=1)
        doc.add_paragraph(
            "本次演练完整覆盖了监测发现、研判抑制、根除恢复与事后总结全流程。"
            "建议后续持续强化边界最小化访问控制、定期离线备份恢复演练及常态化告警联动响应机制。"
        )
        doc.save(str(target_path))

    def extract_template_variables(self, template_file: Path) -> list[str]:
        try:
            tpl = DocxTemplate(str(template_file))
            vars_set = tpl.get_undeclared_template_variables()
            return sorted(vars_set)
        except Exception:
            doc = Document(str(template_file))
            text = "\n".join(p.text for p in doc.paragraphs)
            return sorted(set(re.findall(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}", text)))

    def render_solution_doc(
        self,
        solution_id: int,
        version_no: str,
        variables: dict[str, Any],
        template_path: str = "",
        export_pdf: bool = True,
    ) -> dict[str, str]:
        default_tpl = self.ensure_default_templates()
        tpl_file = Path(template_path) if template_path and Path(template_path).exists() else default_tpl

        safe_ver = re.sub(r"[^a-zA-Z0-9_\-\u4e00-\u9fa5]", "_", version_no or "v1.0")
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_docx = self.out_dir / f"solution_{solution_id}_{safe_ver}_{ts}.docx"

        context = {
            "customer_name": "示例客户单位",
            "industry": "政企",
            "version_no": version_no or "v1.0",
            "drill_date": datetime.now().strftime("%Y-%m-%d"),
            "director_name": "安服导调组长",
            "participants": "安全运维组、网络管理组、应用系统组",
            "emergency_contact": "张工 138-0000-0000",
            "ttl_minutes": "120",
            "drill_scope": "演练箱内网隔离靶场 + 客户侧 WAF/IDS 单向白名单告警验证",
            "target_ip": "172.16.10.20:80",
            "vlan_id": "盒内隔离 / 无外接VLAN",
            "scenario_title": "综合网络安全应急演练",
            "scenario_steps_summary": "1.监测发现与研判 -> 2.网络隔离与止损 -> 3.恶意样本清除与快照恢复 -> 4.复盘总结",
            **variables,
        }

        tpl = DocxTemplate(str(tpl_file))
        tpl.render(context)
        tpl.save(str(out_docx))

        pdf_out_str = ""
        if export_pdf:
            pdf_file = self.convert_to_pdf(out_docx)
            if pdf_file and pdf_file.exists():
                pdf_out_str = str(pdf_file)

        return {
            "template_path": str(tpl_file),
            "docx_path": str(out_docx),
            "pdf_path": pdf_out_str,
        }

    def render_task_report(self, task_id: int, context: dict[str, Any]) -> dict[str, str]:
        self.ensure_default_templates()
        tpl_file = self.tpl_dir / "standard_drill_report_template.docx"
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_docx = self.out_dir / f"drill_report_task_{task_id}_{ts}.docx"
        tpl = DocxTemplate(str(tpl_file))
        tpl.render(context)
        tpl.save(str(out_docx))
        pdf_file = self.convert_to_pdf(out_docx)
        return {
            "docx_path": str(out_docx),
            "pdf_path": str(pdf_file) if pdf_file and pdf_file.exists() else "",
        }

    def convert_to_pdf(self, docx_path: Path) -> Path | None:
        soffice = settings.LIBREOFFICE_BIN or shutil.which("soffice") or shutil.which("libreoffice")
        if not soffice:
            return None
        try:
            subprocess.run(
                [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(docx_path.parent), str(docx_path)],
                check=True,
                timeout=30,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            return docx_path.with_suffix(".pdf")
        except Exception:
            return None


doc_engine = DocEngine()
