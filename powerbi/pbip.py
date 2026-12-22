"""Writes a Power BI project (PBIP: TMDL model and PBIR report) as text files.

The model is described in Python, so table names, measures and visuals are reviewed as code and the
same measures can be compared with the numbers calculated in Python.
"""

import json
import shutil
import uuid
from pathlib import Path

SCHEMA = "https://developer.microsoft.com/json-schemas/fabric"
TYPES = {"string": "type text", "int64": "Int64.Type", "double": "type number", "dateTime": "type date", "boolean": "type logical"}


def tag(*parts: str) -> str:
    """Stable identifier: building twice gives identical files."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "/".join(parts)))


def quoted(name: str) -> str:
    return name if name.isidentifier() else f"'{name}'"


def table_tmdl(name: str, columns: dict[str, str], hidden: tuple = (), formats: dict | None = None) -> str:
    out = [f"table {quoted(name)}", f"\tlineageTag: {tag(name)}", ""]
    for column, kind in columns.items():
        out += [f"\tcolumn {quoted(column)}", f"\t\tdataType: {kind}"]
        out += ["\t\tisHidden"] if column in hidden else []
        if form := (formats or {}).get(column, "yyyy-mm-dd" if kind == "dateTime" else ""):
            out += [f"\t\tformatString: {form}"]
        out += [f"\t\tlineageTag: {tag(name, column)}", "\t\tsummarizeBy: none", f"\t\tsourceColumn: {column}", ""]
    types = ", ".join(f'{{"{c}", {TYPES[k]}}}' for c, k in columns.items())
    out += [f"\tpartition {quoted(name)} = m", "\t\tmode: import", "\t\tsource =", "\t\t\t\tlet",
            f'\t\t\t\t    Csv = ReadCsv("{name}"),',
            f'\t\t\t\t    Typed = Table.TransformColumnTypes(Csv, {{{types}}}, "en-US")',
            "\t\t\t\tin", "\t\t\t\t    Typed", ""]
    return "\n".join(out)


def measures_tmdl(measures: list[tuple[str, str, str, str]]) -> str:
    out = ["table Metrics", f"\tlineageTag: {tag('Metrics')}", ""]
    for name, dax, form, doc in measures:
        out += [f"\t/// {doc}", f"\tmeasure {quoted(name)} = {dax}", f"\t\tformatString: {form}", f"\t\tlineageTag: {tag('Metrics', name)}", ""]
    out += ["\tcolumn Unused", "\t\tdataType: string", "\t\tisHidden", f"\t\tlineageTag: {tag('Metrics', 'Unused')}", "\t\tsummarizeBy: none", "\t\tsourceColumn: Unused", "",
            "\tpartition Metrics = m", "\t\tmode: import", "\t\tsource = #table(type table [Unused = text], {})", ""]
    return "\n".join(out)


def literal(value: str) -> dict:
    return {"expr": {"Literal": {"Value": value}}}


def field(ref: str, active: bool = False) -> dict:
    """'Metrics.X' is a measure; 'Table.X' is a column."""
    table, name = ref.split(".", 1)
    kind = "Measure" if table == "Metrics" else "Column"
    out = {"field": {kind: {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}, "queryRef": ref, "nativeQueryRef": name}
    return out | ({"active": True} if active else {})


def visual(name: str, kind: str, box: tuple[int, int, int, int], roles: dict[str, list[str]], title: str, sort: tuple[str, str] | None = None) -> dict:
    query = {"queryState": {role: {"projections": [field(r, role in ("Category", "Rows")) for r in refs]} for role, refs in roles.items()}}
    if sort:
        query["sortDefinition"] = {"sort": [{"field": field(sort[0])["field"], "direction": sort[1]}]}
    x, y, w, h = box
    body = {"visualType": kind, "query": query, "drillFilterOtherVisuals": True,
            "visualContainerObjects": {"title": [{"properties": {"show": literal("true"), "text": literal("'" + title.replace("'", "''") + "'")}}]}}
    if kind == "slicer":
        body["objects"] = {"data": [{"properties": {"mode": literal("'Dropdown'")}}], "header": [{"properties": {"show": literal("false")}}]}
    if kind == "card":
        body["objects"] = {"labels": [{"properties": {"labelDisplayUnits": literal("1D")}}]}
    if kind == "clusteredBarChart":  # the format of the measure already divides by a billion
        units = {"labelDisplayUnits": literal("1D")}
        body["objects"] = {"valueAxis": [{"properties": units}], "labels": [{"properties": {"show": literal("true"), **units}}]}
    return {"$schema": f"{SCHEMA}/item/report/definition/visualContainer/2.15.0/schema.json", "name": name,
            "position": {"x": x, "y": y, "z": 0, "height": h, "width": w, "tabOrder": 0}, "visual": body}


def text(name: str, box: tuple[int, int, int, int], title: str, subtitle: str) -> dict:
    x, y, w, h = box
    runs = [{"textRuns": [{"value": title, "textStyle": {"fontSize": "24pt", "fontWeight": "bold"}}]},
            {"textRuns": [{"value": subtitle, "textStyle": {"fontSize": "12pt"}}]}]
    return {"$schema": f"{SCHEMA}/item/report/definition/visualContainer/2.15.0/schema.json", "name": name,
            "position": {"x": x, "y": y, "z": 0, "height": h, "width": w, "tabOrder": 0},
            "visual": {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": runs}}]}, "drillFilterOtherVisuals": True}}


def build(root: Path, name: str, data_url: str, tables: dict, measures: list, relationships: list[tuple[str, str]], pages: list[tuple[str, str, list[dict]]]) -> None:
    report, model = root / f"{name}.Report", root / f"{name}.SemanticModel"
    for folder in (report / "definition", model / "definition"):
        shutil.rmtree(folder, ignore_errors=True)

    def put(path: Path, content: str | dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        body = json.dumps(content, indent=2, ensure_ascii=False) + "\n" if isinstance(content, dict) else content
        path.write_text(body, encoding="utf-8", newline="\n")

    put(root / f"{name}.pbip", {"version": "1.0", "artifacts": [{"report": {"path": report.name}}], "settings": {"enableAutoRecovery": True}})
    for folder, kind in ((report, "Report"), (model, "SemanticModel")):
        put(folder / ".platform", {"$schema": f"{SCHEMA}/gitIntegration/platformProperties/2.0.0/schema.json",
                                   "metadata": {"type": kind, "displayName": name}, "config": {"version": "2.0", "logicalId": tag(name, kind)}})
    put(report / "definition.pbir", {"version": "4.0", "datasetReference": {"byPath": {"path": f"../{model.name}"}}})
    put(model / "definition.pbism", {"version": "4.2", "settings": {}})

    d = model / "definition"
    put(d / "database.tmdl", "database\n\tcompatibilityLevel: 1606\n\n")
    put(d / "cultures/en-US.tmdl", "cultureInfo en-US\n\n")
    put(d / "expressions.tmdl", f'''/// Folder or web address with the CSV files. Use a local folder ending in \\ to work offline.
expression DataSource = "{data_url}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]
	lineageTag: {tag("DataSource")}

	annotation PBI_ResultType = Text

expression ReadCsv =
		(name as text) as table =>
		let
		    File =
		        if Text.StartsWith(DataSource, "http")
		        then Web.Contents(DataSource, [RelativePath = name & ".csv"])
		        else File.Contents(DataSource & name & ".csv"),
		    Csv = Csv.Document(File, [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv])
		in
		    Table.PromoteHeaders(Csv, [PromoteAllScalars = true])
	lineageTag: {tag("ReadCsv")}

	annotation PBI_ResultType = Function

''')
    refs = "\n".join(f"ref table {quoted(t)}" for t in [*tables, "Metrics"])
    put(d / "model.tmdl", "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tdiscourageImplicitMeasures\n"
        "\tsourceQueryCulture: en-US\n\tdataAccessOptions\n\t\tlegacyRedirects\n\t\treturnErrorValuesAsNull\n\n"
        f"annotation __PBI_TimeIntelligenceEnabled = 0\n\n{refs}\n\nref cultureInfo en-US\n\n")
    if relationships:
        rel = [f"relationship {tag(a, b)}\n\tfromColumn: {'.'.join(quoted(p) for p in a.split('.', 1))}\n\ttoColumn: {'.'.join(quoted(p) for p in b.split('.', 1))}\n" for a, b in relationships]
        put(d / "relationships.tmdl", "\n".join(rel) + "\n")
    for table, spec in tables.items():
        put(d / f"tables/{table}.tmdl", table_tmdl(table, **spec))
    put(d / "tables/Metrics.tmdl", measures_tmdl(measures))

    r = report / "definition"
    theme = "Fluent2-CY26SU11"
    put(r / "version.json", {"$schema": f"{SCHEMA}/item/report/definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    put(r / "report.json", {
        "$schema": f"{SCHEMA}/item/report/definition/report/3.4.0/schema.json",
        "themeCollection": {"baseTheme": {"name": theme, "reportVersionAtImport": {"visual": "2.15.0", "report": "3.4.0", "page": "2.3.1"}, "type": "SharedResources"}},
        "resourcePackages": [{"name": "SharedResources", "type": "SharedResources", "items": [{"name": theme, "path": f"BaseThemes/{theme}.json", "type": "BaseTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True, "useEnhancedTooltips": True}})
    put(r / "pages/pages.json", {"$schema": f"{SCHEMA}/item/report/definition/pagesMetadata/1.1.0/schema.json",
                                 "pageOrder": [p[0] for p in pages], "activePageName": pages[0][0]})
    for key, label, visuals in pages:
        put(r / f"pages/{key}/page.json", {"$schema": f"{SCHEMA}/item/report/definition/page/2.1.0/schema.json", "name": key,
                                           "displayName": label, "displayOption": "FitToPage", "height": 1080, "width": 1920})
        for v in visuals:
            put(r / f"pages/{key}/visuals/{v['name']}/visual.json", v)
