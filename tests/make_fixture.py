"""A small copy of the SUSEP files with made-up companies, written by hand so every total is known."""

import json
from pathlib import Path

COLUMNS = ("damesano;coenti;cogrupo;coramo;premio_direto;premio_de_seguros;premio_retido;premio_ganho;sinistro_direto;sinistro_retido;desp_com;premio_emitido2;premio_emitido_cap;"
           "despesa_resseguros;sinistro_ocorrido;receita_resseguro;sinistros_ocorridos_cap;recuperacao_sinistros_ocorridos_cap;rvne;conveniodpvat;consorciosefundos")


def months(first: int, last: int) -> list[str]:
    return [f"{y}{m:02d}" for y in range(first, last + 1) for m in range(1, 13)]


def write(folder: Path) -> None:
    """Company 1 (Mapfre) writes 100 a month, company 2 writes 300. Company 3 (300) is bought by Mapfre's rival in 2024."""
    rows, states, groups = [COLUMNS], ["coenti;damesano;ramos;UF;premio_dir;premio_ret;sin_dir;prem_ret_liq;gracodigo;salvados;recuperacao"], ["damesano;coenti;noenti;cogrupo;nogrupo"]
    for m in months(2020, 2024):
        for company, premium, claims, group in (("00001", 100, 50, "MAPFRE   "), ("00002", 300, 210, "TALANX AG"), ("00003", 300, 180, "TALANX AG" if m >= "202401" else "LIBERTY")):
            rows.append(f"{m};{company};1;0531;{premium},50;0;0;{premium};0;0;{premium // 5};0;0;0;{claims};0;0;0;0;0;0")
            groups.append(f"{m};{company};NAME;1;{group}")
            states.append(f"{company};{m};0531;SP;{premium},50;0;{claims};0;05;0;0")
        rows.append(f"{m};00002;1;0588;1000;0;0;1000;0;0;0;0;0;0;1000;0;0;0;0;0;0")  # DPVAT, must be ignored
        states.append(f"00002;{m};0992;SP;5000;0;0;0;09;0;0")  # savings plan, must be ignored
    groups.append("202103;00009;BROKEN ROW")
    names = ["Coenti;Noenti;Cogrupo;Nogrupo", "00001     ;MAPFRE SEGUROS;     ;", "00002     ;HDI SEGUROS;     ;", "00003     ;LIBERTY SEGUROS;     ;"]
    for name, content in (("Ses_seguros", rows), ("SES_UF2", states), ("Ses_grupos_economicos", groups), ("Ses_cias", names)):
        (folder / f"{name}.csv").write_text("\n".join(content) + "\n", encoding="utf-8")
    (folder / "ipca.json").write_text(json.dumps([{"data": f"01/{m[4:]}/{m[:4]}", "valor": "0.00"} for m in months(2020, 2024)]), encoding="utf-8")
