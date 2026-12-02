"""Build the Word report from complete_worksheet.py results. Requires python-docx."""

import csv
import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


RESULTS = Path(__file__).resolve().parents[1] / "res"
DARK = "20354C"


def rows(name: str) -> list[dict[str, str]]:
    with (RESULTS / "tables" / f"{name}.csv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def number(value: str | float, digits: int = 4) -> str:
    return f"{float(value):.{digits}f}"


def style_document(doc: Document) -> None:
    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = section.bottom_margin = Inches(0.88)
    section.left_margin = section.right_margin = Inches(1)
    section.footer_distance = Inches(0.48)

    for name, size, color in (("Normal", 11.5, "18252F"),
                              ("Title", 20, DARK), ("Heading 1", 15, DARK),
                              ("Heading 2", 12, DARK), ("Caption", 9.5, "40556A"),
                              ("Footer", 9, "40556A")):
        style = doc.styles[name]
        style.font.name = "Times New Roman"
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor.from_string(color)
        style.font.italic = False
        fonts = style.element.get_or_add_rPr().rFonts
        for attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            fonts.attrib.pop(qn(f"w:{attr}"), None)
        fonts.set(qn("w:eastAsia"), "Microsoft YaHei")
        style.paragraph_format.space_before = Pt(0)
        style.paragraph_format.space_after = Pt(6)
    normal = doc.styles["Normal"]
    normal.paragraph_format.line_spacing = Pt(16)
    snap = OxmlElement("w:snapToGrid")
    snap.set(qn("w:val"), "0")
    normal.element.get_or_add_pPr().append(snap)
    doc.styles["Caption"].font.bold = False
    doc.styles["Heading 2"].paragraph_format.space_before = Pt(6)
    for border in doc.styles["Title"].element.xpath("./w:pPr/w:pBdr/w:bottom"):
        border.set(qn("w:val"), "nil")

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)
    doc.core_properties.title = "欠拟合与过拟合的识别"
    doc.core_properties.subject = "第 11 讲 Q1–Q8 实验报告"


def paragraph(doc: Document, text: str, label: str = "") -> None:
    p = doc.add_paragraph()
    if label:
        p.add_run(label + "  ").bold = True
    p.add_run(text)


def heading(doc: Document, text: str, new_page: bool = True) -> None:
    p = doc.add_heading(text, level=1)
    p.paragraph_format.page_break_before = new_page


def table(doc: Document, title: str, headers: tuple[str, ...], data: list[tuple[str, ...]],
          widths: tuple[float, ...], numeric: tuple[int, ...] = ()) -> None:
    caption = doc.add_paragraph(title, "Caption")
    caption.paragraph_format.keep_with_next = True
    result = doc.add_table(rows=1, cols=len(headers))
    result.style = "Table Grid"
    result.autofit = False
    for col, width in zip(result.columns, widths):
        col.width = Inches(width)

    for i, values in enumerate([headers, *data]):
        row = result.rows[0] if i == 0 else result.add_row()
        flags = row._tr.get_or_add_trPr()
        flags.append(OxmlElement("w:cantSplit"))
        if i == 0:
            flags.append(OxmlElement("w:tblHeader"))
        for j, (cell, value, width) in enumerate(zip(row.cells, values, widths)):
            cell.width = Inches(width)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = Pt(14)
            p.paragraph_format.keep_with_next = i == 0
            if j in numeric:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            run = p.add_run(value)
            run.font.size = Pt(10)
            run.bold = i == 0
            if i == 0:
                fill = OxmlElement("w:shd")
                fill.set(qn("w:fill"), "E7EEF5")
                cell._tc.get_or_add_tcPr().append(fill)

    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        border = OxmlElement(f"w:{edge}")
        border.set(qn("w:val"), "single")
        border.set(qn("w:sz"), "4")
        border.set(qn("w:color"), "D9D9D9")
        borders.append(border)
    result._tbl.tblPr.append(borders)
    spacer = doc.add_paragraph()
    spacer.paragraph_format.line_spacing = Pt(4)
    spacer.paragraph_format.space_after = Pt(0)


def figure(doc: Document, name: str, caption: str, alt: str, width: float = 6.2) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(3)
    shape = p.add_run().add_picture(str(RESULTS / "figures" / f"{name}.png"), width=Inches(width))
    shape._inline.docPr.set("descr", alt)
    doc.add_paragraph(caption, "Caption")


def write_q1(doc: Document) -> None:
    data = {row["depth"]: row for row in rows("Q1-depth")}
    shallow, best, deep = (data[key] for key in ("1", "2", "unlimited"))
    doc.add_heading("欠拟合与过拟合的识别", level=0)
    paragraph(doc, "第 11 讲实验报告（Q1–Q8）")
    paragraph(doc, "深树在训练集上达到满分，验证 AUC 却从深度 2 的 "
              f"{number(best['validation_auc'])} 降到 {number(deep['validation_auc'])}。"
              "在模拟数据中，提前筛特征、把同一患者分到两侧，以及反复用留出集选模型都能抬高分数。")
    paragraph(doc, "WDBC 有 30 个特征，使用课程的固定分层划分（398 条训练、171 条验证）。"
              "主要指标为 ROC AUC，恶性为阳性。")

    heading(doc, "Q1  树深度与欠拟合、过拟合", new_page=False)
    paragraph(doc, "树越深，训练 AUC 越高，验证 AUC 预计先升后降。", "运行前预测")
    table(doc, "表 1  WDBC 决策树的训练与验证 AUC", ("树的最大深度", "训练 AUC", "验证 AUC", "训练减验证"),
          [("不限" if key == "unlimited" else key, number(row["train_auc"]),
            number(row["validation_auc"]), number(row["auc_gap"])) for key, row in data.items()],
          (1.65, 1.6, 1.6, 1.65), (1, 2, 3))
    figure(doc, "Q1-depth", "图 1  浅树、合适深度与过拟合区间。横轴按实验深度顺序排列。",
           "训练 AUC 逐步升高，验证 AUC 在深度 2 达到最高值，此后下降。", 5.6)
    paragraph(doc, f"深度 1 的训练／验证 AUC 为 {number(shallow['train_auc'])}／"
              f"{number(shallow['validation_auc'])}，均低于深度 2 的 {number(best['train_auc'])}／"
              f"{number(best['validation_auc'])}，呈相对欠拟合。深度 2–3 的验证表现最佳且接近。"
              f"深度 10 和不限深度均为 {number(deep['train_auc'])}／{number(deep['validation_auc'])}，"
              "训练继续变好、验证回落，呈过拟合。")
    paragraph(doc, "欠拟合是模型太简单，训练数据里的可用规律没有学够。"
              "过拟合是模型把训练样本的偶然细节学得太多，到了未见样本上表现下降。")


def write_q2(doc: Document) -> None:
    learning = {(row["n"], row["noise_features"]): row for row in rows("Q2-learning")}
    data = [(n, learning[n, "0"], learning[n, "300"]) for n in ("40", "100", "200", "398")]
    heading(doc, "Q2  样本量和无关特征")
    paragraph(doc, "小样本和 300 个纯噪声特征都会拉低验证 AUC。随样本量增加，噪声造成的差距预计收窄。",
              "运行前预测")
    paragraph(doc, "每轮在同一训练集随机取嵌套子样本，两种特征条件使用相同子样本与固定验证集。"
              "每种条件拟合训练内标准化和逻辑回归，汇总 10 次重复。")
    table(doc, "表 2  两种特征条件的 10 次平均 AUC",
          ("训练 n", "训练\n原始", "训练\n加噪声", "验证\n原始", "验证\n加噪声", "验证差值\n原始 − 加噪声"),
          [(n, number(a["train_mean"]), number(b["train_mean"]), number(a["validation_mean"]),
            number(b["validation_mean"]), number(a["validation_gap"])) for n, a, b in data],
          (0.65, 0.95, 1.05, 1.05, 1.15, 1.65), (0, 1, 2, 3, 4, 5))
    figure(doc, "Q2-learning", "图 2  验证学习曲线。阴影为 10 次 AUC 的均值 ± 1 个样本标准差。",
           "两条验证学习曲线随训练样本量增加而升高，加噪声时 AUC 持续较低，差距逐步收窄。")
    paragraph(doc, "各条件训练 AUC 都接近 1，验证 AUC 却有差距。模型可以在训练样本上几乎完全排序，"
              "同时把噪声误学成可推广的信号。无噪声且 n=398 时，10 次使用相同的全训练集，验证标准差为 0。")
    paragraph(doc, f"验证差值由 n=40 的 {number(data[0][1]['validation_gap'])} 单调缩小到 n=398 的 "
              f"{number(data[-1][1]['validation_gap'])}，仍有差距。组学里变量多、样本少时偶然关联更容易被模型利用。"
              "增加独立样本、使用正则化，并在训练折内筛特征，有助于控制这种风险。")


def write_q3(doc: Document) -> None:
    cv = {row["model"]: row for row in rows("Q3-cv")}
    top = rows("Q3-top-deletions")
    heading(doc, "Q3  折间稳定性与删除单条记录")
    paragraph(doc, "不限深度的决策树会比逻辑回归更依赖训练样本的组成，交叉验证 AUC 波动更大。",
              "运行前预测")
    paragraph(doc, "两个模型在 WDBC 的训练部分共用 5 次重复的分层五折划分。另将 398 条训练记录逐条剔除，"
              "每次重训同一设定的树，比较固定 171 条验证记录的预测。")
    table(doc, "表 3  每个模型 25 个折的 AUC", ("模型", "折数", "均值", "标准差", "最小值", "最大值"),
          [(label, row["folds"], *(number(row[key]) for key in ("mean", "sd", "minimum", "maximum")))
           for label, row in (("不限深度树", cv["tree"]), ("逻辑回归", cv["logistic"]))],
          (1.5, 0.7, 1.08, 1.08, 1.07, 1.07), (1, 2, 3, 4, 5))
    table(doc, "表 4  平均绝对概率变化最大的三条记录",
          ("删除行索引", "平均绝对概率变化", "变化条数／171", "删除后 AUC", "基线 AUC"),
          [(r["removed_train_index"], number(r["mean_absolute_probability_change"]),
            r["changed_validation_predictions"], number(r["validation_auc"]), number(r["baseline_auc"]))
           for r in top], (1.0, 1.55, 1.25, 1.35, 1.35), (0, 1, 2, 3, 4))
    figure(doc, "Q3-stability", "图 3  左图按各模型的折 AUC 从小到大排列。右图为逐条删除的概率变化，"
           "横轴取对数。索引从 0 起，并列时优先列出较小索引。",
           "树的折 AUC 波动更大。删除影响最大的记录时，20 条验证预测发生变化。", 5.9)
    paragraph(doc, f"树的折间标准差为 {number(cv['tree']['sd'])}，逻辑回归为 {number(cv['logistic']['sd'])}。"
              "树对训练扰动更敏感，符合高方差模型的表现。折之间共用样本，标准差用于描述波动。")
    paragraph(doc, "高影响只说明模型依赖这条记录，也可能是它提供了少见但真实的边界信息。"
              "是否纠错要查原始记录和数据质量规则。若根据验证 AUC 上升决定删除哪条记录，该验证集已参与选择，"
              "最终结果应在独立测试集上重新评估。")


def write_q4(doc: Document) -> None:
    scaling = {row["scaler_fit"]: row for row in rows("Q4-scaling")}
    leaky, proper = (scaling[key] for key in ("all_X_leaky", "training_only"))
    scores = {(row["k"], row["method"]): row for row in rows("Q4-feature-selection")}
    comparisons = [(k, scores[k, "global_selection_leaky"], scores[k, "fold_pipeline"])
                   for k in ("5", "20", "50")]
    heading(doc, "Q4  标准化和特征筛选的拟合范围")
    paragraph(doc, "E3 的差异预计很小。E4 无信号数据若先全局筛选，预计 AUC 约 0.75，折内约 0.50。"
              "另将 k=20 改为 5 和 50，预计 k 越大，全局筛选的虚高越明显，折内仍接近 0.50。", "运行前预测")
    table(doc, "表 5  默认设置下的泄露对照", ("实验", "错误 AUC", "正确 AUC", "错误流程使用的验证信息"),
          [("E3 标准化", number(leaky["auc"]), number(proper["auc"]), "验证特征参与均值、方差估计"),
           ("E4 筛选（k=20）", number(comparisons[1][1]["mean"]), number(comparisons[1][2]["mean"]),
            "验证折特征和标签参与特征排序")], (1.35, 0.9, 0.9, 3.35), (1, 2))
    paragraph(doc, "E3 中 scaler 的 fit 范围分别为训练＋验证的 569 行与仅训练的 398 行，"
              f"第一特征均值分别为 {number(leaky['first_feature_mean'])} 和 "
              f"{number(proper['first_feature_mean'])}。两种逻辑回归都只拟合训练特征和标签。")
    paragraph(doc, "E4 错误流程先用全部 180 行的 X、y 拟合筛选器，再于每个训练折（144 行）拟合标准化和模型。"
              "正确流程在每折用 144 行执行 SelectKBest → StandardScaler → LogisticRegression，"
              "将已拟合步骤依次应用到 36 行验证数据，再评分。")
    table(doc, "表 6  附加实验，仅改变 SelectKBest 的 k，20 轮 × 5 折均值",
          ("k", "全局筛选", "折内筛选", "全局减折内"),
          [(k, number(a["mean"]), number(b["mean"]), number(float(a["mean"]) - float(b["mean"])))
           for k, a, b in comparisons], (0.65, 1.95, 1.95, 1.95), (0, 1, 2, 3))
    figure(doc, "Q4-preprocessing", "图 4  左图比较 E3 标准化的拟合范围。右图比较 E4 的筛选位置与 k。",
           "E3 两个 AUC 接近。E4 全局筛选 AUC 随 k 增加，折内 AUC 在 0.5 附近。", 5.6)
    paragraph(doc, "全局筛选从 1000 个噪声变量里挑出了在这批样本中碰巧与标签相关的变量，"
              "验证折标签已影响了入选名单，因此虚高超过预测。自改实验重用同一数据、种子、置换与划分，"
              "观察到全局 AUC 随 k 升高，折内 AUC 都接近 0.50。")
    paragraph(doc, "E4 默认差值约 0.348，远大于 E3 两种做法约 0.001 的差异。"
              "E3 即使影响小也要用训练内标准化，部署到新样本前只能从开发数据估计变换参数。")


def write_q5(doc: Document) -> None:
    split = {row["method"]: row for row in rows("Q5-patient-split")}
    heading(doc, "Q5  新患者预测与患者身份泄露")
    paragraph(doc, "按行随机划分会得到更高 AUC。按患者分组后重叠应为 0，AUC 会回到 0.50 附近。",
              "运行前预测")
    paragraph(doc, "模拟数据含 100 位患者，每人 4 条近似记录、40 个患者指纹特征。标签在患者层随机分配。"
              "两种 70／30 划分分别拟合 1-近邻，各重复 10 次。")
    table(doc, "表 7  划分方式、验证 AUC 与患者重叠",
          ("划分方式", "平均 AUC", "AUC 标准差", "平均重叠人数", "范围（人）"),
          [(label, number(r["auc_mean"]), number(r["auc_sd"]), number(r["overlap_mean"], 1),
            f"{r['overlap_min']}–{r['overlap_max']}") for label, r in
           (("按行分层随机", split["row_split_leaky"]), ("按患者分组", split["group_split"]))],
          (1.6, 1.15, 1.2, 1.35, 1.2), (1, 2, 3, 4))
    figure(doc, "Q5-patient-split", "图 5  每个点是一轮划分，横线为均值。按行划分让大量患者同时出现在两侧。",
           "左图展示两种划分的 AUC，右图显示按患者分组的重叠人数始终为零。")
    paragraph(doc, "按行划分时，近邻容易在训练集中找到同一患者的另一条记录，再复制该患者的标签。"
              "代码已经排除 patient_id 和 visit，40 个指纹特征仍能让模型认出患者。")
    paragraph(doc, "增强副本也和原样本高度相似。先用患者 ID 或原始样本来源划分，再仅增强训练侧，"
              "确保同一来源的所有副本留在同一边。")
    paragraph(doc, "若目标变为同一患者的未来预测，按时间设定预测截点。用截点前可获得的历史拟合和构造特征，"
              "用截点后尚未发生的结果评价，并检查每项特征的可用时间。")


def write_q6(doc: Document) -> None:
    data = rows("Q6-repeated-selection")
    winner = data[-1]
    heading(doc, "Q6  反复挑选留出集最高分")
    paragraph(doc, "从 200 个无预测能力的候选中选出的赢家，复用留出集时 AUC 会偏高，"
              "到新数据时预计仍约 0.50。", "运行前预测")
    paragraph(doc, "每轮比较与标签无关的候选分数。在 80 条留出记录上从前 m 个候选中选最高者，"
              "再使用独立的 400 条新记录评估同一候选。每个预算汇总 100 轮。")
    table(doc, "表 8  按候选数汇总 100 次平均 AUC",
          ("候选数", "复用留出集", "独立新数据", "复用减独立"),
          [(r["candidates"], number(r["reused_mean"]), number(r["fresh_mean"]), number(r["optimism_gap"]))
           for r in data], (1.05, 1.8, 1.8, 1.85), (0, 1, 2, 3))
    figure(doc, "Q6-repeated-selection", "图 6  复用留出集与独立新数据的 AUC。候选数采用对数横轴。",
           "反复选最大值时，留出集 AUC 随候选数增加，新数据 AUC 约为 0.5。")
    paragraph(doc, f"200 个候选时，复用留出集为 {number(winner['reused_mean'])}，"
              f"独立新数据为 {number(winner['fresh_mean'])}。候选越多，越容易挑中恰好适配那一份留出集"
              "标签的分数。新数据的随机误差独立，平均 AUC 仍在 0.50 附近。")
    paragraph(doc, "挑选用的留出集已承担验证角色。应在开发集内调参和选模型，锁定后用完全隔离的测试集"
              "评估一次。若只有一批样本，可用嵌套交叉验证，内层选择，外层评估。"
              "这与多重检验相似：机会增加后，即使所有候选都无信号，也更容易出现一个碰巧突出的结果。")


def write_q7(doc: Document) -> None:
    shift = {row["model"]: row for row in rows("Q7-domain-shift")}
    heading(doc, "Q7  外部掉分与分布变化")
    paragraph(doc, "两个指标的模型会利用原中心强相关的代理指标，反转后 AUC 可能低于 0.50。"
              "只用疾病指标时，两处都应高于 0.50，落差更小。", "运行前预测")
    paragraph(doc, "模拟训练 400 条、内部验证和新中心各 200 条。疾病指标的生成规则相同，"
              "新中心通过 flip=True 将强中心代理的方向从与标签一致改为相反。")
    table(doc, "表 9  两种模型在内部验证和模拟新中心的 AUC",
          ("模型", "内部验证", "模拟新中心", "新中心减内部"),
          [(label, number(r["internal"]), number(r["shifted_simulated_site"]), number(r["new_minus_internal"]))
           for label, r in (("两个指标（含中心代理）", shift["both_markers"]),
                            ("只用疾病指标", shift["biological_only"]))],
          (2.45, 1.3, 1.45, 1.3), (1, 2, 3))
    figure(doc, "Q7-domain-shift", "图 7  同一训练队列拟合的两个模型，在内部验证与模拟新中心评分。",
           "含代理的模型内部 AUC 接近 1，在新中心接近 0。只用疾病指标的落差明显较小。")
    paragraph(doc, "含代理的模型在新中心几乎把阳性与阴性的风险顺序排反。AUC 低于 0.50 表示正例排在"
              "负例前面的概率低于随机参照。只用疾病指标仍保留一定辨别能力，两处估计也受有限样本波动影响。")
    paragraph(doc, "本实验有明确机制：模型依赖了只在原中心成立的代理关系，代理在新中心反转。"
              "传统过拟合要看同分布的未见样本是否也明显掉分。外部掉分还可能来自患者构成、疾病谱、"
              "仪器与采样流程、缺失模式、标签定义差异或样本波动。")
    paragraph(doc, "诊断真实掉分时，应取得各中心的样本量和纳排标准、标签和测量协议、病例构成、"
              "缺失与特征分布、中心分层性能和区间。还应核查各中心的特征与标签关系，"
              "并在相同评估口径下比较移除可疑代理前后的表现。")


def write_q8(doc: Document) -> None:
    heading(doc, "Q8  A 设计面向新患者的验证流程")
    paragraph(doc, "评价单位是此前未见的患者。先确定主要指标和候选模型，再按 patient_id 划分开发集和独立测试集，"
              "同一患者所有采样记录始终归到同一部分。如果要每位患者输出一个风险分数，先确定多次采样的汇总规则。")
    figure(doc, "Q8-patient-workflow", "图 8  先按患者划分，再做患者分组交叉验证和一次独立测试。",
           "患者级划分得到开发集和封存测试集。开发集仅在训练折内增强和拟合，锁定模型后评估封存集一次。")
    paragraph(doc, "开发集使用患者分组的五折交叉验证。在每次循环中，仅对训练折生成增强样本，"
              "再拟合标准化、特征选择和候选模型。验证折保留原始记录，用该折已拟合的变换和模型评分。"
              "用开发集的交叉验证比较候选和超参数，再锁定完整流程。", "开发")
    paragraph(doc, "在全部开发患者上重新拟合锁定的流程，增强仍限于开发患者。解封独立测试集一次，"
              "使用固定变换和模型，按预先指定的单位和指标报告 AUC。", "测试")
    paragraph(doc, "E5 按行划分平均重叠 74.9 位患者，AUC 为 0.9867，按患者分组重叠为 0，AUC 为 0.4729。"
              "因此划分要早于增强并使用患者 ID。E4 折内特征筛选把无信号 AUC 从 0.8441 带回 0.4964，"
              "因此拟合变换要局限在训练折。E6 在 200 个候选时得到 0.6750 的复用分数和 0.5001 的独立分数，"
              "因此把比较模型和调参都放在开发集内。")


def write_summary(doc: Document) -> None:
    heading(doc, "概念小结与复现")
    table(doc, "表 10  五个核心概念及其实验依据",
          ("概念", "用自己的话解释", "本课中的数字例子"),
          [
              ("1 泛化与数据角色", "训练用于拟合，验证用于作选择，独立测试用于评估锁定流程在新数据上的表现。",
               "E6 在 200 候选时，复用集 AUC 0.6750，独立集 0.5001。"),
              ("2 欠拟合与过拟合", "模型过简会遗漏信号。复杂度过高会让训练分数继续上升而新样本表现回落。",
               "E1 不限深度树的训练／验证 AUC 为 1.0000／0.8924，深度 2 验证为 0.9267。"),
              ("3 过拟合的原因与征兆", "少样本、多噪声或高方差模型容易学到偶然规律。验证差距和预测扰动是线索。",
               "E1 加噪声使验证 AUC 在 n=40 时降低 0.0309，在 n=398 时降低 0.0125。"),
              ("4 信息泄露", "评估侧的样本信息、标签或同源实体通过错误流程影响了训练。",
               "E4 全局筛选 0.8441，折内筛选 0.4964。"),
              ("5 选择偏差与分布变化", "反复取最好结果会抬高估计。部署规则改变时，训练时学到的关联可能失效。",
               "E7 含代理的模型由内部 0.9997 降至新中心 0.0005。"),
          ], (1.35, 2.65, 2.5))
    paragraph(doc, "ROC AUC 衡量随机抽取的阳性样本分数高于阴性样本的概率，同分计半。模拟实验以 y=1 为阳性，"
              "基础随机种子为 1111。WDBC 对照使用固定数据划分。重复折、训练子样本及各轮留出划分可以重用记录，"
              "所以报告中的标准差用于描述波动，图 2 阴影用于展示重复间离散程度。"
              "E4–E7 中的随机标签、身份指纹、候选分数和中心反转按各自的模拟设定解释。", "解释范围")
    paragraph(doc, "在课程目录运行下列脚本。实验脚本需要课程 requirements.txt 和 matplotlib，"
              "Word 生成脚本需要 python-docx。数据来源、划分与字段详见 data/README.md。")
    paragraph(doc, "python scripts/complete_worksheet.py")
    paragraph(doc, "python scripts/build_worksheet_report.py")
    version = json.loads((RESULTS / "raw" / "run-manifest.json").read_text(encoding="utf-8"))
    paragraph(doc, f"Python {version['python']}，NumPy {version['numpy']}，pandas {version['pandas']}，"
              f"scikit-learn {version['scikit-learn']}，Matplotlib {version['matplotlib']}。"
              "逐次结果和环境记录在 res/raw，汇总表在 res/tables，图 1–8 在 res/figures。", "本次运行")


def main() -> None:
    doc = Document()
    style_document(doc)
    for write in (write_q1, write_q2, write_q3, write_q4, write_q5, write_q6, write_q7, write_q8, write_summary):
        write(doc)
    output = RESULTS / "lesson11-q1-q8-report.docx"
    doc.save(output)
    print(output)


if __name__ == "__main__":
    main()
