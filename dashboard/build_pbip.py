"""Generate the Power BI project (PBIP: TMDL semantic model + PBIR report) as code.

    python dashboard/build_pbip.py

Writes dashboard/Olist.pbip, dashboard/Olist.SemanticModel/ and dashboard/Olist.Report/.
Open Olist.pbip in Power BI Desktop and click Refresh. Data loads from the Parquet
files published in this repo (dashboard/data/), so it works on any machine.
"""
from __future__ import annotations

import json
import shutil
import uuid
from pathlib import Path

HERE = Path(__file__).parent
MODEL_DIR = HERE / "Olist.SemanticModel"
REPORT_DIR = HERE / "Olist.Report"
DATA_URL = "https://raw.githubusercontent.com/Kayv26/olist-analytics/main/dashboard/data/"
BASE_THEME = "CY26SU05"
BASE_THEME_SRC = Path(r"C:\Program Files\Microsoft Power BI Desktop\bin\WebView2Resources"
                      r"\minerva\sharedresources\BaseThemes") / f"{BASE_THEME}.json"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric"

# ---------------------------------------------------------------------------------
# Design tokens (dark theme)
# ---------------------------------------------------------------------------------
BG = "#18181C"        # page (neutral charcoal)
SIDEBAR = "#0F0F12"   # left navigation rail
CARD = "#25252B"      # visual surface
CARD_ALT = "#2D2D34"  # zebra rows / hover
BORDER = "#34343D"
GRID = "#3A3A44"
INK = "#F1F2F8"       # primary text
INK2 = "#C9C9D1"      # secondary text
MUTED = "#8C8C99"     # axis / labels
TEAL = "#2EC4B6"      # primary accent
AMBER = "#FFB547"
BLUE = "#4D8FF7"
ORANGE = "#FF7A45"
VIOLET = "#9B7BF0"
PINK = "#F06BA8"
GREEN = "#3DDC97"
RED = "#FF5C6C"
FONT = "Segoe UI"
FONT_SEMI = "Segoe UI Semibold"


def gid(name: str) -> str:
    """Deterministic GUID so regenerating the project gives stable diffs."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "olist-pbip/" + name))


def write(path: Path, content) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, (dict, list)):
        content = json.dumps(content, indent=2, ensure_ascii=False)
    path.write_text(content, encoding="utf-8", newline="\n")


# =================================================================================
# 1. SEMANTIC MODEL (TMDL)
# =================================================================================
# table -> list of (column, tmdl dataType, extra properties)
TABLES: dict[str, list[tuple[str, str, dict]]] = {
    "fact_orders": [
        ("order_id", "string", {}), ("customer_unique_id", "string", {"isHidden": True}),
        ("customer_state", "string", {"isHidden": True}), ("order_status", "string", {}),
        ("purchase_date", "dateTime", {"formatString": "dd mmm yyyy", "isHidden": True}),
        ("gmv", "double", {"formatString": "#,0.00"}), ("product_revenue", "double", {"formatString": "#,0.00"}),
        ("freight", "double", {"formatString": "#,0.00"}), ("review_score", "int64", {}),
        ("is_valid_purchase", "boolean", {}), ("is_delivered", "boolean", {}), ("is_on_time", "boolean", {}),
        ("delivery_days", "int64", {}), ("days_vs_estimate", "int64", {}),
        ("delivery_bucket", "string", {"sortByColumn": "delivery_bucket_order"}),
        ("delivery_bucket_order", "int64", {"isHidden": True}),
    ],
    "fact_order_items": [
        ("order_id", "string", {"isHidden": True}), ("product_id", "string", {"isHidden": True}),
        ("price", "double", {"formatString": "#,0.00"}), ("freight_value", "double", {"formatString": "#,0.00"}),
    ],
    "dim_customer": [
        ("customer_unique_id", "string", {}), ("recency_days", "int64", {}), ("frequency", "int64", {}),
        ("monetary", "double", {"formatString": "#,0.00"}), ("r_score", "int64", {}), ("f_score", "int64", {}),
        ("m_score", "int64", {}), ("segment", "string", {"sortByColumn": "segment_order"}),
        ("segment_order", "int64", {"isHidden": True}),
        ("cohort_month", "dateTime", {"formatString": "mmm yyyy"}), ("n_orders", "int64", {}),
        ("eligible_180d", "boolean", {}), ("repeat_180d", "boolean", {}), ("returned_ever", "boolean", {}),
    ],
    "dim_product": [("product_id", "string", {"isHidden": True}), ("category", "string", {})],
    "dim_state": [
        ("state", "string", {}), ("state_name", "string", {}), ("region", "string", {}),
        ("state_label", "string", {}),
    ],
    "dim_date": [
        ("date", "dateTime", {"formatString": "dd mmm yyyy", "isKey": True}), ("year", "int64", {}),
        ("month", "int64", {"isHidden": True}), ("month_start", "dateTime", {"formatString": "mmm yyyy"}),
        ("month_label", "string", {"sortByColumn": "month_sort"}), ("month_sort", "int64", {"isHidden": True}),
    ],
    "cohort_retention": [
        ("cohort_month", "dateTime", {"formatString": "mmm yyyy", "isHidden": True}),
        ("cohort_label", "string", {"sortByColumn": "cohort_sort"}), ("cohort_sort", "int64", {"isHidden": True}),
        ("cohort_customers", "int64", {}), ("month_number", "int64", {}),
        ("month_label", "string", {"sortByColumn": "month_number"}),
        ("active_customers", "int64", {}), ("retention_rate", "double", {"formatString": "0.00%"}),
    ],
    "rfm_segments": [
        ("segment", "string", {"sortByColumn": "segment_order"}), ("customers", "int64", {"formatString": "#,0"}),
        ("share_of_customers", "double", {"formatString": "0.0%"}), ("gmv", "double", {"formatString": "#,0"}),
        ("share_of_gmv", "double", {"formatString": "0.0%"}), ("avg_recency_days", "double", {"formatString": "0"}),
        ("avg_frequency", "double", {"formatString": "0.00"}), ("avg_monetary", "double", {"formatString": "#,0"}),
        ("recommended_action", "string", {}), ("segment_order", "int64", {"isHidden": True}),
    ],
    "time_to_second_order": [
        ("bucket", "string", {"sortByColumn": "bucket_order"}), ("bucket_order", "int64", {"isHidden": True}),
        ("repeat_customers", "int64", {"formatString": "#,0"}), ("share", "double", {"formatString": "0.0%"}),
    ],
}

RELATIONSHIPS = [
    ("fact_orders", "purchase_date", "dim_date", "date", True),
    ("fact_orders", "customer_unique_id", "dim_customer", "customer_unique_id", False),
    ("fact_orders", "customer_state", "dim_state", "state", False),
    ("fact_order_items", "order_id", "fact_orders", "order_id", False),
    ("fact_order_items", "product_id", "dim_product", "product_id", False),
]

VALID = "fact_orders[is_valid_purchase] = TRUE ()"
DELIV = "fact_orders[is_delivered] = TRUE ()"
# (folder, name, DAX, formatString)
MEASURES = [
    # --- Sales ---
    ("Sales", "GMV", f"CALCULATE ( SUM ( fact_orders[gmv] ), {VALID} )", "R$ #,0"),
    ("Sales", "Orders", f"CALCULATE ( COUNTROWS ( fact_orders ), {VALID} )", "#,0"),
    ("Sales", "Customers", f"CALCULATE ( DISTINCTCOUNT ( fact_orders[customer_unique_id] ), {VALID} )", "#,0"),
    ("Sales", "AOV", "DIVIDE ( [GMV], [Orders] )", "R$ #,0.00"),
    ("Sales", "Product Revenue", f"CALCULATE ( SUM ( fact_order_items[price] ), {VALID} )", "R$ #,0"),
    ("Sales", "Category Revenue Top 10",
     "VAR r = RANKX ( ALLSELECTED ( dim_product[category] ), [Product Revenue], , DESC ) "
     "RETURN IF ( NOT ISBLANK ( [Product Revenue] ) && r <= 10, [Product Revenue] )", "R$ #,0"),
    # --- Delivery & reviews ---
    ("Delivery", "Delivered Orders", f"CALCULATE ( COUNTROWS ( fact_orders ), {DELIV} )", "#,0"),
    ("Delivery", "Late Orders",
     f"CALCULATE ( COUNTROWS ( fact_orders ), {DELIV}, fact_orders[is_on_time] = FALSE () )", "#,0"),
    ("Delivery", "On-time Rate", "DIVIDE ( [Delivered Orders] - [Late Orders], [Delivered Orders] )", "0.0%"),
    ("Delivery", "Late Rate", "DIVIDE ( [Late Orders], [Delivered Orders] )", "0.0%"),
    ("Delivery", "Late Rate (min 100 orders)", "IF ( [Delivered Orders] >= 100, [Late Rate] )", "0.0%"),
    ("Delivery", "Avg Delivery Days", f"CALCULATE ( AVERAGE ( fact_orders[delivery_days] ), {DELIV} )", "0.0"),
    ("Delivery", "Avg Review", f"CALCULATE ( AVERAGE ( fact_orders[review_score] ), {DELIV} )", "0.00"),
    ("Delivery", "Negative Reviews",
     f"CALCULATE ( COUNTROWS ( fact_orders ), {DELIV}, fact_orders[review_score] IN {{ 1, 2 }} )", "#,0"),
    ("Delivery", "Reviewed Orders",
     f"CALCULATE ( COUNTROWS ( fact_orders ), {DELIV}, fact_orders[review_score] IN {{ 1, 2, 3, 4, 5 }} )", "#,0"),
    ("Delivery", "Negative Review Rate", "DIVIDE ( [Negative Reviews], [Reviewed Orders] )", "0.0%"),
    ("Delivery", "Late Share of Negative Reviews",
     "DIVIDE ( CALCULATE ( [Negative Reviews], fact_orders[is_on_time] = FALSE () ), [Negative Reviews] )", "0.0%"),
    # --- Retention ---
    ("Retention", "Return Rate 180d",
     "DIVIDE ( CALCULATE ( COUNTROWS ( dim_customer ), dim_customer[eligible_180d] = TRUE (), "
     "dim_customer[repeat_180d] = TRUE () ), CALCULATE ( COUNTROWS ( dim_customer ), "
     "dim_customer[eligible_180d] = TRUE () ) )", "0.00%"),
    ("Retention", "Repeat Customer Share",
     "DIVIDE ( CALCULATE ( COUNTROWS ( dim_customer ), dim_customer[n_orders] >= 2 ), COUNTROWS ( dim_customer ) )",
     "0.0%"),
    ("Retention", "GMV from Repeaters",
     "DIVIDE ( CALCULATE ( SUM ( dim_customer[monetary] ), dim_customer[n_orders] >= 2 ), "
     "SUM ( dim_customer[monetary] ) )", "0.0%"),
    ("Retention", "Retention %",
     "VAR m = SELECTEDVALUE ( cohort_retention[month_number] ) RETURN IF ( m >= 1 && m <= 12, "
     "DIVIDE ( SUM ( cohort_retention[active_customers] ), SUM ( cohort_retention[cohort_customers] ) ) )",
     "0.00%"),
    ("Retention", "Month-1 Retention",
     "CALCULATE ( DIVIDE ( SUM ( cohort_retention[active_customers] ), "
     "SUM ( cohort_retention[cohort_customers] ) ), cohort_retention[month_number] = 1 )", "0.00%"),
    ("Retention", "Repeat Customers", "SUM ( time_to_second_order[repeat_customers] )", "#,0"),
    # --- Segments ---
    ("Segments", "Segment Customers", "SUM ( rfm_segments[customers] )", "#,0"),
    ("Segments", "Share of Customers", "SUM ( rfm_segments[share_of_customers] )", "0.0%"),
    ("Segments", "Share of GMV", "SUM ( rfm_segments[share_of_gmv] )", "0.0%"),
    ("Segments", "Avg Spend per Customer",
     "DIVIDE ( SUM ( rfm_segments[gmv] ), SUM ( rfm_segments[customers] ) )", "R$ #,0"),
    ("Segments", "Avg Days Since Last Order",
     "DIVIDE ( SUMX ( rfm_segments, rfm_segments[avg_recency_days] * rfm_segments[customers] ), "
     "SUM ( rfm_segments[customers] ) )", "0"),
    ("Segments", "One-time High-value GMV Share",
     "CALCULATE ( [Share of GMV], rfm_segments[segment] IN { \"New high-value\", \"Lost big spenders\" } )",
     "0.0%"),
    ("Segments", "Champions Share",
     "CALCULATE ( [Share of Customers], rfm_segments[segment] = \"Champions\" )", "0.0%"),
    ("Delivery", "Gauge Min", "0", "0%"),
    ("Delivery", "Gauge Max", "1", "0%"),
    ("Delivery", "On-time Target", "0.95", "0%"),
    # --- Formatting helpers (used for conditional colours) ---
    ("Formatting", "Retention Cell Color",
     "VAR v = [Retention %] RETURN SWITCH ( TRUE (), ISBLANK ( v ), BLANK (), "
     f"v >= 0.006, \"{TEAL}\", v >= 0.0045, \"#27A79D\", v >= 0.0035, \"#218A84\", "
     "v >= 0.0025, \"#1D6E6C\", v >= 0.0015, \"#1B5556\", v > 0, \"#22383A\", \"#2B2B32\" )", None),
    ("Formatting", "Retention Font Color",
     f"IF ( [Retention %] >= 0.0035, \"#FFFFFF\", \"{INK2}\" )", None),
    ("Formatting", "Delivery Bucket Color",
     f"IF ( SELECTEDVALUE ( fact_orders[delivery_bucket_order] ) >= 3, \"{RED}\", \"{TEAL}\" )", None),
    ("Formatting", "State Late Color",
     f"VAR v = [Late Rate (min 100 orders)] RETURN SWITCH ( TRUE (), v >= 0.12, \"{RED}\", "
     f"v >= 0.08, \"{AMBER}\", \"{TEAL}\" )", None),
    ("Formatting", "Category Bar Color",
     "VAR r = RANKX ( ALLSELECTED ( dim_product[category] ), [Product Revenue], , DESC ) "
     f"RETURN SWITCH ( TRUE (), r <= 3, \"{TEAL}\", r <= 6, \"{BLUE}\", \"{VIOLET}\" )", None),
    ("Formatting", "Second Order Color",
     f"IF ( SELECTEDVALUE ( time_to_second_order[bucket_order] ) = 1, \"{ORANGE}\", \"{TEAL}\" )", None),
]


def q(name: str) -> str:
    return "'" + name.replace("'", "''") + "'"


def tmdl_table(table: str, columns) -> str:
    lines = [f"table {q(table)}", f"\tlineageTag: {gid('t/' + table)}", ""]
    if table == "dim_date":
        lines.insert(1, "\tdataCategory: Time")
    for name, dtype, props in columns:
        lines.append(f"\tcolumn {q(name)}")
        lines.append(f"\t\tdataType: {dtype}")
        for k in ("formatString", "isHidden", "isKey", "sortByColumn"):
            if k in props:
                v = props[k]
                if v is True:
                    lines.append(f"\t\t{k}")
                elif k == "sortByColumn":
                    lines.append(f"\t\t{k}: {q(v)}")
                else:
                    lines.append(f"\t\t{k}: {v}")
        lines.append(f"\t\tlineageTag: {gid(f'c/{table}/{name}')}")
        summarize = "sum" if dtype in ("double",) and name not in ("retention_rate",) else "none"
        lines.append(f"\t\tsummarizeBy: {summarize}")
        lines.append(f"\t\tsourceColumn: {name}")
        lines.append("")
        lines.append("\t\tannotation SummarizationSetBy = Automatic")
        lines.append("")
    lines += [
        f"\tpartition {q(table)} = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\t\tlet",
        f"\t\t\t\t    Source = Parquet.Document(Binary.Buffer(Web.Contents(DataUrl, [RelativePath = \"{table}.parquet\"])))",
        "\t\t\t\tin",
        "\t\t\t\t    Source",
        "",
        "\tannotation PBI_ResultType = Table",
        "",
    ]
    return "\n".join(lines)


def tmdl_measures() -> str:
    lines = ["table _Measures", f"\tlineageTag: {gid('t/_Measures')}", ""]
    for folder, name, dax, fmt in MEASURES:
        lines.append(f"\tmeasure {q(name)} = {dax}")
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        lines.append(f"\t\tdisplayFolder: {folder}")
        lines.append(f"\t\tlineageTag: {gid('m/' + name)}")
        lines.append("")
    lines += [
        "\tcolumn Dummy",
        "\t\tdataType: string",
        "\t\tisHidden",
        f"\t\tlineageTag: {gid('c/_Measures/Dummy')}",
        "\t\tsummarizeBy: none",
        "\t\tsourceColumn: Dummy",
        "",
        "\t\tannotation SummarizationSetBy = Automatic",
        "",
        "\tpartition _Measures = m",
        "\t\tmode: import",
        "\t\tsource =",
        "\t\t\t\tlet",
        "\t\t\t\t    Source = #table(type table [Dummy = text], {})",
        "\t\t\t\tin",
        "\t\t\t\t    Source",
        "",
        "\tannotation PBI_ResultType = Table",
        "",
    ]
    return "\n".join(lines)


def build_model() -> None:
    if MODEL_DIR.exists():
        shutil.rmtree(MODEL_DIR)
    d = MODEL_DIR / "definition"
    write(MODEL_DIR / "definition.pbism", {
        "$schema": f"{SCHEMA}/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2", "settings": {}})
    write(MODEL_DIR / ".platform", {
        "$schema": f"{SCHEMA}/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "SemanticModel", "displayName": "Olist"},
        "config": {"version": "2.0", "logicalId": gid("semanticmodel")}})
    write(d / "database.tmdl", "database\n\tcompatibilityLevel: 1600\n")
    table_names = ["_Measures"] + list(TABLES)
    write(d / "model.tmdl", "\n".join([
        "model Model",
        "\tculture: en-US",
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
        "\tsourceQueryCulture: en-US",
        "\tdataAccessOptions",
        "\t\tlegacyRedirects",
        "\t\treturnErrorValuesAsNull",
        "",
        "annotation PBI_QueryOrder = " + json.dumps(["DataUrl"] + table_names),
        "",
        *[f"ref table {q(t)}" for t in table_names],
        "",
    ]))
    write(d / "expressions.tmdl", "\n".join([
        f"expression DataUrl = \"{DATA_URL}\" meta [IsParameterQuery=true, Type=\"Text\", IsParameterQueryRequired=true]",
        f"\tlineageTag: {gid('e/DataUrl')}",
        "",
        "\tannotation PBI_ResultType = Text",
        "",
    ]))
    rel_lines = []
    for ft, fc, tt, tc, is_date in RELATIONSHIPS:
        rel_lines.append(f"relationship {gid(f'r/{ft}.{fc}')}")
        if is_date:
            rel_lines.append("\tjoinOnDateBehavior: datePartOnly")
        rel_lines.append(f"\tfromColumn: {q(ft)}.{q(fc)}")
        rel_lines.append(f"\ttoColumn: {q(tt)}.{q(tc)}")
        rel_lines.append("")
    write(d / "relationships.tmdl", "\n".join(rel_lines))
    write(d / "tables" / "_Measures.tmdl", tmdl_measures())
    for t, cols in TABLES.items():
        write(d / "tables" / f"{t}.tmdl", tmdl_table(t, cols))


# =================================================================================
# 2. REPORT (PBIR)
# =================================================================================
def lit(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return f"{v}L"
    if isinstance(v, float):
        return f"{v}D"
    return "'" + str(v).replace("'", "''") + "'"


def L(v) -> dict:
    return {"expr": {"Literal": {"Value": lit(v)}}}


def C(hex_: str) -> dict:
    return {"solid": {"color": L(hex_)}}


def M(name: str, table: str = "_Measures") -> dict:
    return {"Measure": {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}


def Col(table: str, name: str) -> dict:
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}


def MC(name: str) -> dict:
    """Colour driven by a measure that returns a hex string (field-value conditional formatting)."""
    return {"solid": {"color": {"expr": M(name)}}}


def P(field: dict, display: str | None = None) -> dict:
    inner = next(iter(field.values()))
    table = inner["Expression"]["SourceRef"]["Entity"]
    prop = inner["Property"]
    p = {"field": field, "queryRef": f"{table}.{prop}", "nativeQueryRef": prop}
    if display:
        p["displayName"] = display
    return p


def props(**kw) -> dict:
    out = {}
    for k, v in kw.items():
        out[k] = v if isinstance(v, dict) else L(v)
    return out


def obj(selector: dict | None = None, **kw) -> dict:
    o = {"properties": props(**kw)}
    if selector:
        o["selector"] = selector
    return o


ALL_POINTS = {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}


class Page:
    def __init__(self, name: str, display: str, subtitle: str):
        self.name, self.display, self.subtitle = name, display, subtitle
        self.visuals: list[dict] = []
        self.z = 0

    def add(self, name, vtype, x, y, w, h, query=None, objects=None, vco=None, sort=None):
        self.z += 1000
        visual = {"visualType": vtype}
        if query:
            visual["query"] = {"queryState": query}
            if sort:
                visual["query"]["sortDefinition"] = {"sort": sort, "isDefaultSort": False}
        if objects:
            visual["objects"] = objects
        if vco:
            visual["visualContainerObjects"] = vco
        visual["drillFilterOtherVisuals"] = True
        self.visuals.append({
            "$schema": f"{SCHEMA}/item/report/definition/visualContainer/1.0.0/schema.json",
            "name": name,
            "position": {"x": x, "y": y, "z": self.z, "height": h, "width": w, "tabOrder": self.z},
            "visual": visual,
        })


def title_vco(title: str, subtitle: str | None = None, color: str | None = None, **extra) -> dict:
    """Short uppercase label; subtitles are intentionally dropped so numbers carry the page."""
    vco = {"title": [obj(show=True, text=title.upper(), fontColor=C(color or INK2), fontSize=9.0, fontFamily=FONT_SEMI,
                         alignment="left")],
           "subTitle": [obj(show=False)]}
    vco.update(extra)
    return vco


def bare(**extra) -> dict:
    """Container with no chrome: no background, border, title, header, padding."""
    vco = {
        "background": [obj(show=False)],
        "border": [obj(show=False)],
        "title": [obj(show=False)],
        "dropShadow": [obj(show=False)],
        "visualHeader": [obj(show=False)],
        "padding": [obj(top=0.0, bottom=0.0, left=0.0, right=0.0)],
    }
    vco.update(extra)
    return vco


def panel(color: str, radius: float = 12.0, transparency: float = 0.0, border: str | None = None,
          pad: float = 0.0) -> dict:
    return bare(
        background=[obj(show=True, color=C(color), transparency=transparency)],
        border=[obj(show=border is not None, color=C(border or color), radius=radius)],
        padding=[obj(top=pad, bottom=pad, left=pad, right=pad)],
    )


def text_runs(*paras, align: str | None = None) -> dict:
    """paras: list of lists of (text, size_pt, colour, bold)."""
    out = []
    for runs in paras:
        para = {"textRuns": [
            {"value": t, "textStyle": {"fontSize": f"{s}pt", "color": c, "fontFamily": FONT_SEMI if b else FONT,
                                       **({"fontWeight": "bold"} if b else {})}}
            for t, s, c, b in runs]}
        if align:
            para["horizontalTextAlignment"] = align
        out.append(para)
    return {"general": [{"properties": {"paragraphs": out}}]}


PAGES_META = [
    ("overview", "◧   Overview", "◧"),
    ("retention", "↻   Retention", "↻"),
    ("delivery", "➤   Delivery", "➤"),
    ("segments", "◎   Segments", "◎"),
]
MAIN_X = 216
MAIN_W = 1048


def sidebar(page: Page, filters: bool) -> None:
    page.add("sb_panel", "textbox", 0, 0, 200, 720, objects=text_runs([("", 8, INK, False)]),
             vco=panel(SIDEBAR, radius=0.0))
    page.add("sb_logo", "textbox", 18, 20, 170, 54, objects=text_runs(
        [("◆ ", 17, TEAL, True), ("OLIST", 17, INK, True)],
        [("E-commerce analytics", 8.5, MUTED, False)]), vco=bare())
    page.add("sb_nav_label", "textbox", 18, 92, 170, 18, objects=text_runs(
        [("DASHBOARDS", 7.5, MUTED, True)]), vco=bare())
    states = {
        "default": dict(font=INK2, fill=SIDEBAR, transp=0.0),
        "hover": dict(font=INK, fill=CARD, transp=0.0),
        "selected": dict(font=TEAL, fill=TEAL, transp=82.0),
    }
    page.add("sb_nav", "pageNavigator", 12, 114, 176, 176, objects={
        "text": [obj({"id": sid}, fontColor=C(st["font"]), fontSize=10.5, fontFamily=FONT_SEMI,
                     horizontalAlignment="left", leftMargin=14.0) for sid, st in states.items()],
        "fill": [obj({"id": sid}, show=True, fillColor=C(st["fill"]), transparency=st["transp"])
                 for sid, st in states.items()],
        "outline": [obj({"id": sid}, show=False, lineColor=C(st["fill"]), transparency=100.0)
                    for sid, st in states.items()],
        "shape": [obj(tileShape="rectangleRounded", roundEdge=10.0)],
        "layout": [obj(orientation=1.0)],
    }, vco=bare())
    page.add("sb_filter_label", "textbox", 18, 300, 170, 18, objects=text_runs(
        [("FILTERS", 7.5, MUTED, True)]), vco=bare())
    if filters:
        slicer(page, "slc_year", "dim_date", "year", "Year", 322)
        slicer(page, "slc_region", "dim_state", "region", "Region", 386)
        slicer(page, "slc_state", "dim_state", "state_label", "State", 450)
    else:
        page.add("sb_filter_note", "textbox", 18, 322, 168, 80, objects=text_runs(
            [("All customers · filters off", 8.5, MUTED, False)]), vco=bare())
    page.add("sb_footer", "textbox", 18, 664, 170, 44, objects=text_runs(
        [("Source: Olist (Kaggle)", 7.5, MUTED, False)],
        [("github.com/Kayv26/olist-analytics", 7.5, TEAL, False)]), vco=bare())


def page_header(page: Page, title: str, subtitle: str) -> None:
    page.add("hdr_title", "textbox", MAIN_X, 18, 760, 40, objects=text_runs(
        [(title, 18, INK, True)]), vco=bare())
    page.add("hdr_pill", "textbox", 1092, 22, 172, 30, objects=text_runs(
        [("●  ", 8, TEAL, True), ("Jan 2017 – Aug 2018", 9, INK2, False)], align="center"),
        vco=panel(CARD, radius=15.0, border=BORDER, pad=5.0))


def kpi(page: Page, i: int, measure: str, label: str, icon: str, accent: str, units: int | None = None,
        precision: int | None = None, value_color: str = INK) -> None:
    w = (MAIN_W - 4 * 12) // 5
    x = MAIN_X + i * (w + 12)
    y, h = 74, 84
    page.add(f"kpi{i}_panel", "textbox", x, y, w, h, objects=text_runs([("", 8, INK, False)]),
             vco=panel(CARD, radius=12.0, border=BORDER))
    page.add(f"kpi{i}_strip", "shape", x + 14, y + h - 4, w - 28, 3, objects={
        "shape": [obj(tileShape="rectangle")],
        "fill": [obj({"id": "default"}, show=True, fillColor=C(accent), transparency=0.0)],
        "outline": [obj({"id": "default"}, show=False)],
    }, vco=bare())
    page.add(f"kpi{i}_icon", "textbox", x + 14, y + 20, 44, 44, objects=text_runs(
        [(icon, 15, accent, True)], align="center"),
        vco=panel(accent, radius=10.0, transparency=80.0, pad=8.0))
    labels = dict(color=C(value_color), fontSize=22.0, fontFamily=FONT_SEMI)
    if units is not None:
        labels["labelDisplayUnits"] = float(units)
    if precision is not None:
        labels["labelPrecision"] = precision
    page.add(f"kpi{i}_value", "card", x + 62, y + 6, w - 68, h - 12,
             query={"Values": {"projections": [P(M(measure), label)]}},
             objects={"labels": [obj(**labels)],
                      "categoryLabels": [obj(show=True, color=C(MUTED), fontSize=8.0, fontFamily=FONT)],
                      "wordWrap": [obj(show=True)]},
             vco=bare())


def slicer(page: Page, name: str, table: str, column: str, label: str, y: int) -> None:
    page.add(name, "slicer", 14, y, 172, 56,
             query={"Values": {"projections": [P(Col(table, column), label)]}},
             objects={
                 "data": [obj(mode="Dropdown")],
                 "header": [obj(show=True, text=label, fontColor=C(MUTED), fontSize=8.0, fontFamily=FONT_SEMI,
                                outline="None")],
                 "items": [obj(fontColor=C(INK), fontSize=9.0, background=C(CARD), outline="None")],
             },
             vco=panel(SIDEBAR, radius=8.0, pad=4.0))


def insight_box(page: Page, name: str, x, y, w, h, heading: str, bullets: list[tuple[str, str]]) -> None:
    paras = [[("✦  ", 9, AMBER, True), (heading.upper(), 8, AMBER, True)], [("", 3, INK, False)]]
    for color, b in bullets:
        paras.append([("●  ", 8, color, True), (b, 9, INK2, False)])
        paras.append([("", 3, INK, False)])
    page.add(name, "textbox", x, y, w, h, objects=text_runs(*paras),
             vco=panel(CARD, radius=12.0, border=BORDER, pad=16.0))


def axis_objs(value_fmt_units: float | None = None, labels: bool = False, label_units: float | None = None,
              label_precision: int | None = None) -> dict:
    o = {
        "categoryAxis": [obj(show=True, labelColor=C(MUTED), fontSize=8.0, showAxisTitle=False, gridlineShow=False)],
        "valueAxis": [obj(show=True, labelColor=C(MUTED), fontSize=8.0, showAxisTitle=False, gridlineShow=True,
                          gridlineColor=C(GRID), gridlineThickness=1.0, gridlineStyle="dotted")],
        "legend": [obj(show=False)],
    }
    if value_fmt_units is not None:
        o["valueAxis"][0]["properties"]["labelDisplayUnits"] = L(value_fmt_units)
    if labels:
        lp = dict(show=True, color=C(INK), fontSize=9.0, fontFamily=FONT_SEMI)
        if label_units is not None:
            lp["labelDisplayUnits"] = label_units
        if label_precision is not None:
            lp["labelPrecision"] = label_precision
        o["labels"] = [obj(**lp)]
    return o


def hidden_value_axis() -> list:
    return [obj(show=False, gridlineShow=False, showAxisTitle=False)]


# --------------------------------------------------------------------------------
def page_overview() -> Page:
    p = Page("overview", "Executive Overview", "")
    sidebar(p, filters=True)
    page_header(p, "Executive Overview", "Sales, customers and satisfaction at a glance · valid purchases only")
    kpi(p, 0, "GMV", "Gross merchandise value", "R$", TEAL, units=1000000, precision=1)
    kpi(p, 1, "Orders", "Valid orders", "▤", AMBER, units=1000, precision=1)
    kpi(p, 2, "Customers", "Unique customers", "◉", BLUE, units=1000, precision=1)
    kpi(p, 3, "AOV", "Average order value", "⌀", ORANGE, units=1, precision=0)
    kpi(p, 4, "Avg Review", "Avg review score", "★", VIOLET, precision=2)

    p.add("gmv_trend", "areaChart", MAIN_X, 170, 640, 290,
          query={"Category": {"projections": [P(Col("dim_date", "month_label"), "Month")]},
                 "Y": {"projections": [P(M("GMV"))]}},
          sort=[{"field": Col("dim_date", "month_label"), "direction": "Ascending"}],
          objects=axis_objs(value_fmt_units=1000000.0) | {
              "dataPoint": [obj({"metadata": "_Measures.GMV"}, fill=C(TEAL))],
              "lineStyles": [obj(strokeWidth=3.0, showMarker=True, markerSize=4.0, lineStyle="solid",
                                 areaShow=True, areaTransparency=70.0)],
          },
          vco=title_vco("Monthly GMV (R$)", color=TEAL, subtitle=
                        "Monthly gross merchandise value (R$ millions)"))

    p.add("top_categories", "clusteredBarChart", 868, 170, 396, 538,
          query={"Category": {"projections": [P(Col("dim_product", "category"), "Category")]},
                 "Y": {"projections": [P(M("Category Revenue Top 10"), "Revenue")]}},
          sort=[{"field": M("Category Revenue Top 10"), "direction": "Descending"}],
          objects=axis_objs(labels=True, label_units=1000.0, label_precision=0) | {
              "dataPoint": [obj(ALL_POINTS, fill=MC("Category Bar Color"))],
              "valueAxis": hidden_value_axis(),
              "categoryAxis": [obj(show=True, labelColor=C(INK2), fontSize=9.0, showAxisTitle=False,
                                   maxMarginFactor=40.0)],
              "layout": [obj(barGap=0.35)],
          },
          vco=title_vco("Top 10 categories · revenue", color=BLUE))

    p.add("orders_region", "donutChart", MAIN_X, 472, 312, 236,
          query={"Category": {"projections": [P(Col("dim_state", "region"), "Region")]},
                 "Y": {"projections": [P(M("Orders"))]}},
          sort=[{"field": M("Orders"), "direction": "Descending"}],
          objects={
              "legend": [obj(show=True, position="Right", labelColor=C(INK2), fontSize=8.5)],
              "labels": [obj(show=False)],
              "slices": [obj(innerRadiusRatio=72.0)],
          },
          vco=title_vco("Orders by region", color=AMBER))
    p.add("donut_center", "card", MAIN_X + 70, 472 + 108, 100, 50,
          query={"Values": {"projections": [P(M("Orders"), "orders")]}},
          objects={"labels": [obj(color=C(INK), fontSize=15.0, fontFamily=FONT_SEMI, labelDisplayUnits=1000.0,
                                  labelPrecision=1)],
                   "categoryLabels": [obj(show=True, color=C(MUTED), fontSize=7.5)]},
          vco=bare())

    p.add("ontime_gauge", "gauge", 540, 472, 316, 236,
          query={"Y": {"projections": [P(M("On-time Rate"), "On-time")]},
                 "MinValue": {"projections": [P(M("Gauge Min"))]},
                 "MaxValue": {"projections": [P(M("Gauge Max"))]},
                 "TargetValue": {"projections": [P(M("On-time Target"), "Target")]}},
          objects={
              "dataPoint": [obj(fill=C(TEAL), target=C(AMBER))],
              "calloutValue": [obj(show=True, color=C(INK), fontSize=26.0, fontFamily=FONT_SEMI, labelPrecision=1)],
              "labels": [obj(show=False)],
              "target": [obj(show=True, color=C(AMBER), fontSize=8.0)],
          },
          vco=title_vco("On-time delivery vs 95% target", color=GREEN))
    return p


def page_retention() -> Page:
    p = Page("retention", "Customer Retention", "")
    sidebar(p, filters=False)
    page_header(p, "Customer Retention", "Do customers come back? Cohorts by month of first purchase")
    kpi(p, 0, "Return Rate 180d", "180-day return rate", "↻", AMBER, precision=2, value_color=AMBER)
    kpi(p, 1, "Repeat Customer Share", "Customers with 2+ orders", "2×", TEAL, precision=1)
    kpi(p, 2, "GMV from Repeaters", "GMV from repeat buyers", "R$", BLUE, precision=1)
    kpi(p, 3, "Month-1 Retention", "Month-1 retention", "M1", ORANGE, precision=2)
    kpi(p, 4, "Customers", "Unique customers", "◉", VIOLET, units=1000, precision=1)

    p.add("cohort_matrix", "pivotTable", MAIN_X, 170, 640, 538,
          query={"Rows": {"projections": [P(Col("cohort_retention", "cohort_label"), "Cohort")]},
                 "Columns": {"projections": [P(Col("cohort_retention", "month_label"), "Month")]},
                 "Values": {"projections": [P(M("Retention %"), "Retention")]}},
          objects={
              "values": [obj({"data": [{"dataViewWildcard": {"matchingOption": 1}}],
                              "metadata": "_Measures.Retention %"},
                             backColor=MC("Retention Cell Color"), fontColor=MC("Retention Font Color")),
                         obj(fontSize=7.5, fontFamily=FONT, backColorPrimary=C(CARD), backColorSecondary=C(CARD),
                             fontColorPrimary=C(INK2), fontColorSecondary=C(INK2))],
              "columnHeaders": [obj(fontColor=C(MUTED), backColor=C(CARD), fontSize=8.0, fontFamily=FONT_SEMI,
                                    alignment="Center", outlineStyle=0.0)],
              "rowHeaders": [obj(fontColor=C(INK2), backColor=C(CARD), fontSize=7.5, fontFamily=FONT,
                                 outlineStyle=0.0)],
              "subTotals": [obj(rowSubtotals=False, columnSubtotals=False)],
              "grid": [obj(gridVertical=True, gridVerticalColor=C(CARD), gridVerticalWeight=2.0,
                           gridHorizontal=True, gridHorizontalColor=C(CARD), gridHorizontalWeight=2.0,
                           outlineColor=C(CARD), rowPadding=2.0, textSize=7.5)],
              "general": [obj(layout="Outline")],
          },
          vco=title_vco("Cohort retention · months 1–12", color=TEAL, subtitle=
                        "% of each first-purchase cohort ordering in month M1–M12 · blank = not yet observable"))

    p.add("retention_curve", "lineChart", 868, 170, 396, 264,
          query={"Category": {"projections": [P(Col("cohort_retention", "month_number"), "Months since 1st order")]},
                 "Y": {"projections": [P(M("Retention %"), "Avg retention")]}},
          sort=[{"field": Col("cohort_retention", "month_number"), "direction": "Ascending"}],
          objects=axis_objs() | {
              "dataPoint": [obj({"metadata": "_Measures.Retention %"}, fill=C(AMBER))],
              "lineStyles": [obj(strokeWidth=3.0, showMarker=True, markerSize=5.0)],
              "categoryAxis": [obj(show=True, labelColor=C(MUTED), fontSize=8.0, showAxisTitle=True,
                                   titleColor=C(MUTED), titleFontSize=8.0, axisType="Categorical",
                                   gridlineShow=False)],
          },
          vco=title_vco("Avg retention curve", color=AMBER))

    p.add("time_to_second", "clusteredColumnChart", 868, 444, 396, 264,
          query={"Category": {"projections": [P(Col("time_to_second_order", "bucket"), "Time to 2nd order")]},
                 "Y": {"projections": [P(M("Repeat Customers"), "Customers")]}},
          sort=[{"field": Col("time_to_second_order", "bucket"), "direction": "Ascending"}],
          objects=axis_objs(labels=True) | {
              "dataPoint": [obj(ALL_POINTS, fill=MC("Second Order Color"))],
              "valueAxis": hidden_value_axis()},
          vco=title_vco("Time to 2nd order", color=ORANGE, subtitle=
                        "Split checkouts, not loyalty: excluded from the return rate"))
    return p


def page_delivery() -> Page:
    p = Page("delivery", "Delivery Experience", "")
    sidebar(p, filters=True)
    page_header(p, "Delivery Experience", "How fulfilment drives customer satisfaction · delivered orders")
    kpi(p, 0, "On-time Rate", "On-time delivery", "✓", GREEN, precision=1, value_color=GREEN)
    kpi(p, 1, "Late Rate", "Late deliveries", "!", RED, precision=1, value_color=RED)
    kpi(p, 2, "Avg Delivery Days", "Avg days to deliver", "⏱", BLUE, precision=1)
    kpi(p, 3, "Negative Review Rate", "1–2★ review rate", "★", AMBER, precision=1)
    kpi(p, 4, "Late Share of Negative Reviews", "Bad reviews from late", "%", ORANGE, precision=1,
        value_color=ORANGE)

    p.add("review_by_bucket", "clusteredColumnChart", MAIN_X, 170, 420, 276,
          query={"Category": {"projections": [P(Col("fact_orders", "delivery_bucket"), "Delivery vs estimate")]},
                 "Y": {"projections": [P(M("Avg Review"), "Avg review")]}},
          sort=[{"field": Col("fact_orders", "delivery_bucket"), "direction": "Ascending"}],
          objects=axis_objs(labels=True, label_precision=2) | {
              "dataPoint": [obj(ALL_POINTS, fill=MC("Delivery Bucket Color"))],
              "valueAxis": [obj(show=False, gridlineShow=False, showAxisTitle=False, start=0.0, end=5.0)]},
          vco=title_vco("Review score by delivery timing", color=VIOLET, subtitle=
                        "Avg review by actual vs. estimated delivery · red = late"))

    p.add("late_trend", "areaChart", 648, 170, 616, 276,
          query={"Category": {"projections": [P(Col("dim_date", "month_label"), "Month")]},
                 "Y": {"projections": [P(M("Late Rate"))]}},
          sort=[{"field": Col("dim_date", "month_label"), "direction": "Ascending"}],
          objects=axis_objs() | {
              "dataPoint": [obj({"metadata": "_Measures.Late Rate"}, fill=C(RED))],
              "lineStyles": [obj(strokeWidth=3.0, showMarker=True, markerSize=4.0, areaShow=True,
                                 areaTransparency=75.0)]},
          vco=title_vco("Late-delivery rate · monthly", color=RED, subtitle=
                        "Share of delivered orders arriving after the estimated date, by purchase month"))

    p.add("late_by_state", "clusteredColumnChart", MAIN_X, 458, MAIN_W, 250,
          query={"Category": {"projections": [P(Col("dim_state", "state"), "State")]},
                 "Y": {"projections": [P(M("Late Rate (min 100 orders)"), "Late rate")]}},
          sort=[{"field": M("Late Rate (min 100 orders)"), "direction": "Descending"}],
          objects=axis_objs(labels=True, label_precision=1) | {
              "dataPoint": [obj(ALL_POINTS, fill=MC("State Late Color"))], "valueAxis": hidden_value_axis(),
              "layout": [obj(barGap=0.3)]},
          vco=title_vco("Late-delivery rate by state", color=AMBER, subtitle=
                        "Late rate by customer state (100+ delivered orders) · red ≥ 12%, amber ≥ 8%, teal < 8%"))
    return p


def page_segments() -> Page:
    p = Page("segments", "Customer Segments (RFM)", "")
    sidebar(p, filters=False)
    page_header(p, "Customer Segments", "RFM segmentation (Recency · Frequency · Monetary) and what to do with each")
    kpi(p, 0, "Segment Customers", "Customers segmented", "◉", TEAL, units=1000, precision=1)
    kpi(p, 1, "One-time High-value GMV Share", "Big-spender GMV", "R$", ORANGE, precision=1,
        value_color=ORANGE)
    kpi(p, 2, "Champions Share", "Champions", "♛", AMBER, precision=1)
    kpi(p, 3, "Avg Spend per Customer", "Avg spend per customer", "⌀", BLUE, units=1, precision=0)
    kpi(p, 4, "Avg Days Since Last Order", "Days since last order", "⏱", VIOLET, units=1, precision=0)

    p.add("segment_share", "clusteredBarChart", MAIN_X, 170, 520, 320,
          query={"Category": {"projections": [P(Col("rfm_segments", "segment"), "Segment")]},
                 "Y": {"projections": [P(M("Share of Customers")), P(M("Share of GMV"))]}},
          sort=[{"field": M("Share of GMV"), "direction": "Descending"}],
          objects=axis_objs(labels=True, label_precision=1) | {
              "dataPoint": [obj({"metadata": "_Measures.Share of Customers"}, fill=C(TEAL)),
                            obj({"metadata": "_Measures.Share of GMV"}, fill=C(AMBER))],
              "legend": [obj(show=True, position="Top", labelColor=C(INK2), fontSize=8.0)],
              "valueAxis": hidden_value_axis(),
              "categoryAxis": [obj(show=True, labelColor=C(INK2), fontSize=8.5, showAxisTitle=False)],
              "labels": [obj(show=True, color=C(INK2), fontSize=7.5, labelPrecision=1)],
              "layout": [obj(barGap=0.25)]},
          vco=title_vco("Customers vs GMV share", color=TEAL, subtitle=
                        "Share of customers vs. share of GMV by segment"))

    p.add("segment_scatter", "scatterChart", 748, 170, 516, 320,
          query={"Category": {"projections": [P(Col("rfm_segments", "segment"), "Segment")]},
                 "Series": {"projections": [P(Col("rfm_segments", "segment"), "Segment")]},
                 "X": {"projections": [P(M("Avg Days Since Last Order"), "Days since last order")]},
                 "Y": {"projections": [P(M("Avg Spend per Customer"), "Avg spend (R$)")]},
                 "Size": {"projections": [P(M("Segment Customers"), "Customers")]}},
          objects=axis_objs() | {
              "legend": [obj(show=True, position="Right", labelColor=C(INK2), fontSize=8.0, showTitle=False)],
              "categoryLabels": [obj(show=False)],
              "categoryAxis": [obj(show=True, labelColor=C(MUTED), fontSize=8.0, showAxisTitle=True,
                                   titleColor=C(MUTED), titleFontSize=8.0, gridlineShow=False,
                                   start=0.0, end=460.0)],
              "valueAxis": [obj(show=True, labelColor=C(MUTED), fontSize=8.0, showAxisTitle=True,
                                titleColor=C(MUTED), titleFontSize=8.0, gridlineShow=True, gridlineColor=C(GRID),
                                gridlineStyle="dotted")],
              "bubbles": [obj(bubbleSize=-5.0)]},
          vco=title_vco("Recency vs spend", color=VIOLET))

    widths = {"rfm_segments.segment": 150.0, "_Measures.Segment Customers": 90.0,
              "_Measures.Share of Customers": 95.0, "_Measures.Share of GMV": 80.0,
              "_Measures.Avg Spend per Customer": 90.0, "_Measures.Avg Days Since Last Order": 130.0,
              "rfm_segments.recommended_action": 330.0}
    p.add("segment_table", "tableEx", MAIN_X, 502, MAIN_W, 206,
          query={"Values": {"projections": [
              P(Col("rfm_segments", "segment"), "Segment"),
              P(M("Segment Customers"), "Customers"),
              P(M("Share of Customers"), "% customers"),
              P(M("Share of GMV"), "% GMV"),
              P(M("Avg Spend per Customer"), "Avg spend"),
              P(M("Avg Days Since Last Order"), "Days since last order"),
              P(Col("rfm_segments", "recommended_action"), "Recommended action"),
          ]}},
          sort=[{"field": M("Share of GMV"), "direction": "Descending"}],
          objects={
              "columnHeaders": [obj(fontColor=C(INK), backColor=C(CARD_ALT), fontSize=8.5, fontFamily=FONT_SEMI,
                                    outlineStyle=0.0)],
              "values": [obj(fontColorPrimary=C(INK2), fontColorSecondary=C(INK2), backColorPrimary=C(CARD),
                             backColorSecondary=C(CARD_ALT), fontSize=8.0, outlineStyle=0.0)],
              "total": [obj(totals=False)],
              "grid": [obj(gridHorizontal=False, gridVertical=False, outlineColor=C(CARD), rowPadding=1.0)],
              "columnWidth": [obj({"metadata": k}, value=v) for k, v in widths.items()],
              "dataBars": [],
          },
          vco=title_vco("Segment playbook", color=AMBER))
    for v in p.visuals:
        objs = v["visual"].get("objects", {})
        for k in [k for k, val in objs.items() if val == []]:
            del objs[k]
    return p


# --------------------------------------------------------------------------------
THEME = {
    "name": "Olist Slate",
    "dataColors": [TEAL, AMBER, BLUE, ORANGE, VIOLET, PINK, GREEN, RED, "#5BC0EB", "#C3E88D"],
    "background": CARD,
    "foreground": INK,
    "secondaryBackground": CARD_ALT,
    "backgroundLight": CARD_ALT,
    "backgroundNeutral": BORDER,
    "foregroundNeutralSecondary": MUTED,
    "foregroundNeutralTertiary": BORDER,
    "firstLevelElements": INK2,
    "secondLevelElements": MUTED,
    "thirdLevelElements": BORDER,
    "fourthLevelElements": MUTED,
    "tableAccent": TEAL,
    "good": GREEN, "neutral": AMBER, "bad": RED,
    "maximum": TEAL, "center": "#1D6E6C", "minimum": CARD,
    "textClasses": {
        "callout": {"fontSize": 20, "fontFace": FONT_SEMI, "color": INK},
        "title": {"fontSize": 11, "fontFace": FONT_SEMI, "color": INK},
        "header": {"fontSize": 10, "fontFace": FONT_SEMI, "color": INK},
        "label": {"fontSize": 9, "fontFace": FONT, "color": INK2},
    },
    "visualStyles": {
        "*": {"*": {
            "background": [{"show": True, "color": {"solid": {"color": CARD}}, "transparency": 0}],
            "border": [{"show": True, "color": {"solid": {"color": BORDER}}, "radius": 12}],
            "dropShadow": [{"show": True, "color": {"solid": {"color": "#000000"}}, "position": "Outer",
                            "preset": "Custom", "shadowSpread": 0, "shadowBlur": 12, "angle": 90,
                            "shadowDistance": 3, "transparency": 70}],
            "padding": [{"top": 12, "bottom": 10, "left": 14, "right": 14}],
            "visualHeader": [{"show": True, "background": {"solid": {"color": CARD}},
                              "foreground": {"solid": {"color": MUTED}}, "transparency": 0}],
            "visualTooltip": [{"background": {"solid": {"color": SIDEBAR}},
                               "titleFontColor": {"solid": {"color": MUTED}},
                               "valueFontColor": {"solid": {"color": INK}}}],
            "title": [{"fontColor": {"solid": {"color": INK}}, "fontSize": 11, "fontFamily": FONT_SEMI}],
            "subTitle": [{"fontColor": {"solid": {"color": MUTED}}, "fontSize": 8.5}],
            "categoryAxis": [{"labelColor": {"solid": {"color": MUTED}}, "titleColor": {"solid": {"color": MUTED}},
                              "gridlineShow": False}],
            "valueAxis": [{"labelColor": {"solid": {"color": MUTED}}, "titleColor": {"solid": {"color": MUTED}},
                           "gridlineColor": {"solid": {"color": GRID}}}],
            "legend": [{"labelColor": {"solid": {"color": INK2}}}],
            "labels": [{"color": {"solid": {"color": INK2}}}],
        }},
        "page": {"*": {
            "background": [{"color": {"solid": {"color": BG}}, "transparency": 0}],
            "outspace": [{"color": {"solid": {"color": SIDEBAR}}, "transparency": 0}],
        }},
        "slicer": {"*": {
            "items": [{"fontColor": {"solid": {"color": INK}}, "background": {"solid": {"color": CARD}}}],
            "header": [{"fontColor": {"solid": {"color": MUTED}}}],
        }},
    },
}


def build_report() -> None:
    if REPORT_DIR.exists():
        shutil.rmtree(REPORT_DIR)
    write(REPORT_DIR / "definition.pbir", {
        "$schema": f"{SCHEMA}/item/report/definitionProperties/1.0.0/schema.json",
        "version": "4.0",
        "datasetReference": {"byPath": {"path": "../Olist.SemanticModel"}}})
    write(REPORT_DIR / ".platform", {
        "$schema": f"{SCHEMA}/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "Report", "displayName": "Olist"},
        "config": {"version": "2.0", "logicalId": gid("report")}})

    res = REPORT_DIR / "StaticResources"
    (res / "SharedResources" / "BaseThemes").mkdir(parents=True, exist_ok=True)
    shutil.copy2(BASE_THEME_SRC, res / "SharedResources" / "BaseThemes" / f"{BASE_THEME}.json")
    write(res / "RegisteredResources" / "OlistSlate.json", THEME)

    d = REPORT_DIR / "definition"
    write(d / "version.json", {"$schema": f"{SCHEMA}/item/report/definition/versionMetadata/1.0.0/schema.json",
                               "version": "2.0.0"})
    write(d / "report.json", {
        "$schema": f"{SCHEMA}/item/report/definition/report/1.0.0/schema.json",
        "themeCollection": {
            "baseTheme": {"name": BASE_THEME, "reportVersionAtImport": "5.68", "type": "SharedResources"},
            "customTheme": {"name": "OlistSlate.json", "reportVersionAtImport": "5.68",
                            "type": "RegisteredResources"},
        },
        "layoutOptimization": "None",
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources",
             "items": [{"name": BASE_THEME, "path": f"BaseThemes/{BASE_THEME}.json", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources",
             "items": [{"name": "OlistSlate.json", "path": "OlistSlate.json", "type": "CustomTheme"}]},
        ],
        "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized",
                     "defaultDrillFilterOtherVisuals": True, "allowChangeFilterTypes": True,
                     "useEnhancedTooltips": True, "useDefaultAggregateDisplayName": True},
    })
    pages = [page_overview(), page_retention(), page_delivery(), page_segments()]
    write(d / "pages" / "pages.json", {
        "$schema": f"{SCHEMA}/item/report/definition/pagesMetadata/1.0.0/schema.json",
        "pageOrder": [p.name for p in pages], "activePageName": pages[0].name})
    for p in pages:
        write(d / "pages" / p.name / "page.json", {
            "$schema": f"{SCHEMA}/item/report/definition/page/1.0.0/schema.json",
            "name": p.name, "displayName": {n: l for n, l, _ in PAGES_META}[p.name],
            "displayOption": "FitToPage", "height": 720, "width": 1280,
            "objects": {
                "background": [obj(color=C(BG), transparency=0.0)],
                "outspace": [obj(color=C(SIDEBAR), transparency=0.0)],
            }})
        for v in p.visuals:
            write(d / "pages" / p.name / "visuals" / v["name"] / "visual.json", v)


def build() -> None:
    build_model()
    build_report()
    write(HERE / "Olist.pbip", {
        "$schema": f"{SCHEMA}/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0",
        "artifacts": [{"report": {"path": "Olist.Report"}}],
        "settings": {"enableAutoRecovery": True}})
    n_vis = sum(1 for _ in (REPORT_DIR / "definition" / "pages").rglob("visual.json"))
    print(f"PBIP written: {len(TABLES) + 1} tables, {len(MEASURES)} measures, 4 pages, {n_vis} visuals")


if __name__ == "__main__":
    build()
