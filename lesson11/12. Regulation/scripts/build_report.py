"""Package an E1–E3 run and build the illustrated Word report."""

import argparse
import json
from pathlib import Path
from shutil import copyfile
from statistics import mean, stdev

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
import docx
import matplotlib

from plot_results import CALIBRATION, NAMES, RES, build_figures, read_rows


ARTIFACTS = (
    "E1-comparison.csv", "E1-coefficients.csv", "E1-path.csv",
    "E2-cv-grid.csv", "E2-nested-folds.csv",
    "E3-metrics.csv", "E3-bootstrap.csv", "E3-calibration.csv", "run-settings.json",
)

INK = "202830"
MUTED = "4B5B66"
FEATURES = ("mean_radius", "radius_error")


def element(tag, **attrs):
    node = OxmlElement(f"w:{tag}")
    for key, value in attrs.items():
        node.set(qn(f"w:{key}"), str(value))
    return node


def style(document, name, size, *, bold=False, color=INK, after=5, before=0,
          keep=False, chinese="Microsoft YaHei"):
    styles = document.styles
    if name not in styles:
        styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
    item = styles[name]
    item.font.name = "Times New Roman"
    item.font.size = Pt(size)
    item.font.bold = bold
    item.font.color.rgb = RGBColor.from_string(color)
    fonts = item.element.get_or_add_rPr().rFonts
    fonts.set(qn("w:eastAsia"), chinese)
    for attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        fonts.attrib.pop(qn(f"w:{attr}"), None)
    pf = item.paragraph_format
    pf.space_before, pf.space_after = Pt(before), Pt(after)
    pf.line_spacing = 1.16
    pf.keep_with_next = keep
    return item


def new_document():
    doc = Document()
    doc.core_properties.title = "正则化、内部验证与概率校准"
    doc.core_properties.subject = "第 12 讲 WDBC 对照实验"
    doc.core_properties.author = ""
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin = section.right_margin = Cm(1.9)
    section.top_margin, section.bottom_margin = Cm(1.75), Cm(1.65)
    section.footer_distance = Cm(0.75)
    style(doc, "Normal", 10.5, chinese="SimSun")
    style(doc, "Title", 20.5, bold=True, keep=True, after=5)
    style(doc, "Heading 1", 14, bold=True, before=9, after=5, keep=True)
    style(doc, "Heading 2", 11, bold=True, before=8, after=4, keep=True)
    style(doc, "Report Caption", 9, color=MUTED, after=7, chinese="SimSun")
    style(doc, "Report Table Title", 9, bold=True, before=5, after=4, keep=True)
    style(doc, "Report Cell", 9.5, after=0, chinese="SimSun")
    style(doc, "Report Meta", 9.5, color=MUTED, after=9)
    title = doc.styles["Title"].element
    for border in title.xpath("./w:pPr/w:pBdr/w:bottom"):
        border.set(qn("w:val"), "nil")
    footer = section.footer.paragraphs[0]
    footer.style = "Report Meta"
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer.add_run()._r.append(element("fldSimple", instr="PAGE"))
    return doc


def table(doc, title, header, rows, widths, *, text_cols=(0,)):
    doc.add_paragraph(title, "Report Table Title")
    table = doc.add_table(rows=1, cols=len(header))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    for column, width in zip(table.columns, widths):
        column.width = Cm(width)

    for index, values in enumerate([header, *rows]):
        row = table.rows[0] if index == 0 else table.add_row()
        properties = row._tr.get_or_add_trPr()
        properties.append(element("cantSplit"))
        if index == 0:
            properties.append(element("tblHeader"))
        for col, (cell, value, width) in enumerate(zip(row.cells, values, widths)):
            cell.width = Cm(width)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            para = cell.paragraphs[0]
            para.style = "Report Cell"
            para.paragraph_format.space_before = Pt(3.2)
            para.paragraph_format.space_after = Pt(3.2)
            para.paragraph_format.keep_with_next = index == 0
            para.alignment = (WD_ALIGN_PARAGRAPH.LEFT if col in text_cols
                              else WD_ALIGN_PARAGRAPH.RIGHT)
            para.add_run(str(value)).bold = index == 0
            if index == 0:
                borders = element("tcBorders")
                borders.append(element("bottom", val="single", sz=4, color="83909A"))
                cell._tc.get_or_add_tcPr().append(borders)
    borders = element("tblBorders")
    borders.append(element("top", val="single", sz=8, color=INK))
    borders.append(element("bottom", val="single", sz=8, color=INK))
    table._tbl.tblPr.append(borders)


def figure(doc, out, index, caption):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.keep_with_next = True
    para.paragraph_format.space_before = Pt(7)
    para.paragraph_format.space_after = Pt(3)
    picture = para.add_run().add_picture(str(out / f"{NAMES[index - 1]}.png"), width=Cm(17.1))
    picture._inline.docPr.set("descr", caption)
    doc.add_paragraph(caption, "Report Caption")


def fmt(value, places=4):
    return f"{float(value):.{places}f}"


def build_report(data, out):
    doc = new_document()
    p = doc.add_paragraph
    h = doc.add_heading
    comparison = read_rows(data, "E1-comparison.csv")
    test = [row for row in comparison if row["split"] == "locked_test"]
    coeff = {(r["model"], r["feature"]): r["coefficient"]
             for r in read_rows(data, "E1-coefficients.csv")}
    paths = {(r["model"], float(r["C"])): r for r in read_rows(data, "E1-path.csv")}
    cv = next(r for r in read_rows(data, "E2-cv-grid.csv") if r["selected"] == "1")
    folds = read_rows(data, "E2-nested-folds.csv")
    scores = [float(r["outer_auc"]) for r in folds]
    cv_gap = float(cv["mean_auc"]) - mean(scores)
    e3 = read_rows(data, "E3-metrics.csv")[0]
    intervals = {r["metric"]: r for r in read_rows(data, "E3-bootstrap.csv")}
    calibration = read_rows(data, "E3-calibration.csv")
    cal = {name: [r for r in calibration if r["model"] == name] for name in CALIBRATION}
    weak, moderate, strong = (cal[name] for name in CALIBRATION)
    settings = json.loads((data / "run-settings.json").read_text(encoding="utf-8"))

    p("正则化、内部验证与概率校准", "Title")
    p("生物医学数据科学　第 12 讲实验报告　　2026-12-09", "Report Meta")
    h("1　问题与初步判断", level=1)
    p("已知：内部 ROC AUC 反映同批数据上的排序能力。缺少：独立评价、阈值误差和目标医院的概率校准。"
      "待比较：L1 的稀疏性与 L2 的收缩、普通与嵌套交叉验证，以及不同惩罚下的概率。")
    p("初步预测：L1 会产生零系数，L2 主要缩小系数。更强的收缩可能降低验证 AUC。"
      "普通 CV 的最高均值可能偏乐观。约 30% 的预测概率需用相应区间的观察比例核查。")
    h("2　数据与方法", level=1)
    p("WDBC 乳腺细针穿刺数据共 569 条样本（恶性 212，阳性为 1），使用 30 个连续特征，排除编号与历史划分。"
      f"按样本和标签分层（种子 {settings['seed']}），训练、验证、锁定测试分别为 341、114、114 例。"
      "E1 和 E3 固定模型只在 341 例上拟合。E2 与 E3 校准用开发集 455 例（恶性 170）。"
      "标准化随逻辑回归封装在流水线中，仅在相应训练折拟合。")
    h("3　结果", level=1)
    h("E1　系数结构与正则化路径", level=2)
    names = ["近似无惩罚", "L1", "L2", "Elastic Net"]
    rows = [
        (display, row["nonzero"], fmt(row["mean_abs_coefficient"], 3),
         *(fmt(coeff[row["model"], key], 3) for key in FEATURES),
         fmt(row["auc"]), fmt(row["sensitivity"]), fmt(row["specificity"]))
        for display, row in zip(names, test)
    ]
    table(doc, "表 1　训练集标准化系数与锁定测试集表现（恶性 42/114，阈值 0.5）",
          ("模型", "非零数", "平均 |β|", "平均半径 β", "半径误差 β", "ROC AUC", "敏感度", "特异度"),
          rows, (2.65, 1.4, 1.9, 2.35, 2.35, 2.2, 2.1, 2.1))
    p("近似无惩罚为 L2（C = 10⁶），其余 C = 1，Elastic Net 的 L1 比例为 0.5。以 |β| > 10⁻⁶ 计非零。"
      "近似无惩罚模型训练集 341 例全部判对，分离使系数偏大。L1 压掉平均半径系数并保留半径误差，"
      "L2 两项均收缩，Elastic Net 收缩后共有 25 个非零系数。", "Report Caption")
    figure(doc, out, 1,
           f"图 1　正则化路径。a 非零系数数。b 验证 AUC（114 例）。L1 在 C ≤ 0.003 时 AUC 为 0.500。"
           f"C = 100 时两者均保留 30 项、训练 AUC 为 1.000，验证 AUC 约 {fmt(paths['L1', 100.0]['validation_auc'], 3)}。")
    p(f"L1 以 {test[1]['nonzero']} 个非零系数取得 {fmt(test[1]['auc'])} 的测试 AUC，"
      f"其敏感度为 {test[1]['tp']}/42，L2 为 {test[2]['tp']}/42。若要判断细小优势是否稳定，"
      "需在独立病例上比较配对 AUC 差值、阈值表现及其区间。")

    h("E2　所选配置与外层评价", level=1).paragraph_format.page_break_before = True
    p("开发集先按同一套分层五折比较 12 个候选。嵌套 CV 沿用这五个外层划分，"
      "每个外层训练部分用分层四折选择惩罚和 C，再用整个外层训练部分重拟合。")
    figure(doc, out, 2,
           f"图 2　调参与外层评价。a 每种惩罚的五折均值，空心圈为 {cv['model']}、C = {float(cv['C']):g}。"
           "b 每个外层留出折的 AUC，标记继承相应惩罚类型的形状和颜色，虚线为普通五折最高均值。")
    table(doc, "表 2　嵌套交叉验证的外层结果（每折训练 364 例，留出 91 例）",
          ("外层折", "内层选中惩罚", "C", "内层最高均值", "外层 ROC AUC"),
          [(r["fold"], r["model"], f"{float(r['C']):g}", fmt(r["inner_best_auc"]), fmt(r["outer_auc"]))
           for r in folds], (2.4, 4.8, 2.0, 4.0, 4.0), text_cols=(0, 1))
    p(f"普通五折最高均值 ± 样本 SD 为 {fmt(cv['mean_auc'])} ± {fmt(cv['sd_auc'])}。"
      f"嵌套外层为 {mean(scores):.4f} ± {stdev(scores):.4f}，两均值相差 {cv_gap:.4f} AUC。", "Report Caption")
    figure(doc, out, 3,
           "图 3　外层第 1 折。内层每个训练折拟合标准化与模型，用内层留出折的 AUC 选参数。"
           "选定后在全部外层训练样本上重拟合，外层留出折仅作变换、预测与评分。")
    p("两均值接近与本数据较强的排序信号和较小的候选网格相符。外层评价的对象是"
      "以 364 例启动调参的流程，普通五折最高均值还受候选选择影响，二者的差值只作描述。"
      "折间训练集重叠，样本 SD 用来描述折间波动。")

    h("E3　阈值证据与概率校准", level=1).paragraph_format.page_break_before = True
    p(f"预设 L2（C = 1）在锁定测试集评估，共 {e3['n']} 例，其中恶性 {e3['positives']} 例。"
      f"阈值 0.5 得 TP = {e3['tp']}、FN = {e3['fn']}、TN = {e3['tn']}、FP = {e3['fp']}。")
    metrics = ("auc", "sensitivity", "specificity", "brier")
    labels = ("ROC AUC", "敏感度", "特异度", "Brier 分数")
    counts = ("—", f"{e3['tp']}/42", f"{e3['tn']}/72", "—")
    table(doc, "表 3　锁定测试指标与 95% bootstrap 区间",
          ("指标", "分子/分母", "估计", "95% 区间"),
          [(label, count, fmt(intervals[key]["estimate"]),
            f"[{fmt(intervals[key]['ci_low'])}, {fmt(intervals[key]['ci_high'])}]")
           for key, label, count in zip(metrics, labels, counts)], (5.2, 3.0, 3.6, 5.4))
    p("对 114 个（标签、预测）对有放回抽样 2,000 次，取百分位区间，反映固定模型在本测试评价中的抽样不确定性。"
      "Q2 的样本 SD 描述各验证折得分的波动。", "Report Caption")
    figure(doc, out, 4,
           "图 4　开发集 455 例的五折折外校准。点对应五个等宽概率箱中的非空箱，"
           "n 为该区间样本量，灰色虚线为理想校准。三个面板共享概率坐标。")
    p(f"三个模型的折外 AUC 依次为 {fmt(weak[0]['auc'])}、{fmt(moderate[0]['auc'])}、"
      f"{fmt(strong[0]['auc'])}，Brier 分数分别为 {fmt(weak[0]['brier'])}、{fmt(moderate[0]['brier'])}、"
      f"{fmt(strong[0]['brier'])}。近似无惩罚时，预测接近 1 的 170 例中有 161 例恶性。"
      "C = 0.01 将概率压向中间，均值 0.465 的 21 例实际恶性率 76.2%。")
    p("预测约 30% 时，C = 1 对应区间的平均概率为 28.0%，观察比例为 3/11（27.3%）。"
      "C = 0.01 相应为 28.1% 与 9/56（16.1%）。C = 1 的 Brier 最低，中间各箱仅 7–11 例，"
      "单箱的一致性仍需更多样本核实。")

    h("4　小样本高维患者研究的验证方案", level=1).paragraph_format.page_break_before = True
    p("目标为拟部署医院符合入组条件、首次接受评估的新患者。预先定义索引时点、结局窗口及可用变量。"
      "120 位患者、5,000 个特征，以患者为划分与计分单位。重复采样始终同组，"
      "按预先固定规则取一条合格索引记录，避免使用索引时点后的信息。")
    table(doc, "表 4　从开发到独立医院评价",
          ("阶段", "可用数据与操作"),
          [
              ("① 分组分层", "按患者结局分层，先核查阳性和阴性患者数。优先外层 5 折，目标每个外层评估折两类各 ≥ 5 人。"
               "不足时尝试外层 3 折并按余量减少内层折数，逐折核实两类均出现。若仍不可行，先补样本。"),
              ("② 内层开发", "只用外层训练患者。内层训练折拟合填补、标准化、特征筛选及模型，"
               "用内层留出预测选择特征数、惩罚和 C。在外层训练患者的内层折外预测上，按预设的敏感度目标定阈值。"),
              ("③ 内部评价", "每个外层训练部分按所选配置重拟合整个流水线，在外层留出患者上一次性生成风险和阈值判断。"
               "资源有限时将嵌套 CV 作为现有内部证据，并列出各折的患者数和阳性数。"),
              ("④ 冻结与外验", "用全部开发患者重做选择和折外阈值估计，重拟合后冻结变量、变换、模型和阈值。"
               "在另一家医院连续入组的独立队列上实施一次同口径评价，记录患病率与测量差异。"),
              ("⑤ 结果报告", "报告 ROC AUC、敏感度/特异度及分母、Brier 分数、校准曲线和各箱人数。"
               "对外部固定模型评价按患者重采样，报告 95% 区间。"),
          ], (3.55, 13.65), text_cols=(0, 1))
    p(f"两项实验证据支持方案。E2 的选参均值 {fmt(cv['mean_auc'])}、外层均值 {mean(scores):.4f}，"
      "且各折选择不同，支持把选参放在内层。E3 中强惩罚模型的折外 AUC 为 0.9913，"
      "约 28% 的预测区间实际为 16.1%，支持在目标医院单独报告校准。")
    h("5　修订后的判断", level=1)
    p("当前 WDBC 结果支持继续做目标医院验证。即使 AUC 超过 0.99，不同 C 的概率也可能明显偏离观察比例。"
      "下一步收集独立医院连续病例、恶性结局和测量信息，以核查冻结模型的排序、阈值差错与校准。"
      "本报告的实证范围为 WDBC 内部评价。")
    h("复现信息", level=2)
    grid = "、".join(f"{value:g}" for value in settings["c_grid"])
    p(f"WDBC 本地快照为 lesson10 的 wdbc.csv（来源 DOI 10.24432/C5DW2B）。在本讲目录运行 "
      f"python scripts/run_experiments.py，然后运行 python scripts/build_report.py。"
      f"种子 {settings['seed']}，E2 网格 C = {grid}。L2 用 L-BFGS，L1 与 Elastic Net 用 SAGA，迭代上限 10,000。"
      f"Python {settings.get('python', '未记录')}，scikit-learn {settings['sklearn']}，"
      f"NumPy {settings['numpy']}，Matplotlib {matplotlib.__version__}，python-docx {docx.__version__}。",
      "Report Caption")

    doc.save(out / "regularization-validation-report.docx")


def main():
    root = RES.parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=root / ".tmp" / "lesson12" / "default")
    parser.add_argument("--out", type=Path, default=RES)
    args = parser.parse_args()
    archived = args.out / "data"
    sources = [args.data / name for name in ARTIFACTS]
    missing = [str(source) for source in sources if not source.is_file()]
    if missing:
        parser.error("Missing experiment artifacts: " + ", ".join(missing))
    archived.mkdir(parents=True, exist_ok=True)
    for source in sources:
        destination = archived / source.name
        if source.resolve() != destination.resolve():
            copyfile(source, destination)
    build_figures(archived, args.out)
    build_report(archived, args.out)


if __name__ == "__main__":
    main()
