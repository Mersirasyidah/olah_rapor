return load_dummy_data()
    except Exception:
        return load_dummy_data()

# =========================================================
# FUNGSI PERHITUNGAN DAN LOGIKA VALIDASI
# =========================================================

def calculate_nr(df_input: pd.DataFrame) -> pd.DataFrame:
    """
    Menghitung NR menggunakan:
    PTS (kolom N Excel)       = bobot 1
    Avg_LM (kolom Q Excel)    = bobot 2
    SAS (kolom O Excel)       = bobot 1

    Pembagi dihitung dinamis: bobot hanya dihitung jika nilai > 0.
    """
    df = df_input.copy()

    # Rata-rata TP tetap dihitung untuk kebutuhan tampilan/validasi.
    tp_cols = ['TP1', 'TP2', 'TP3', 'TP4', 'TP5']
    df['Avg_TP'] = df[tp_cols].replace(0.0, np.nan).mean(axis=1).round(2)

    # Rata-rata Lingkup Materi (LM), yang menjadi komponen Q di Excel.
    lm_cols = ['LM_1', 'LM_2', 'LM_3', 'LM_4', 'LM_5']
    df['Avg_LM'] = df[lm_cols].replace(0.0, np.nan).mean(axis=1).round(2)

    # Rata-rata PSA tetap dihitung untuk ditampilkan di Excel,
    # tetapi TIDAK digunakan dalam perhitungan NR.
    df['Avg_PSA'] = np.where(
        (df['PTS'] + df['SAS']) > 0.0,
        (df['PTS'] + df['SAS']) / 2,
        0.0
    ).round(2)

    # NR = (PTS*1 + Avg_LM*2 + SAS*1) / total bobot nilai yang terisi.
    nilai_n = pd.to_numeric(df['PTS'], errors='coerce').fillna(0.0)
    nilai_q = pd.to_numeric(df['Avg_LM'], errors='coerce').fillna(0.0)
    nilai_o = pd.to_numeric(df['SAS'], errors='coerce').fillna(0.0)

    pembilang = nilai_n + (2 * nilai_q) + nilai_o

    penyebut = (
        (nilai_n > 0).astype(int) * 1
        + (nilai_q > 0).astype(int) * 2
        + (nilai_o > 0).astype(int) * 1
    )

    nilai_sebelum_pembulatan = np.divide(
        pembilang,
        penyebut,
        out=np.zeros(len(df), dtype=float),
        where=penyebut > 0
    )

    # Menyamakan pembulatan dengan Excel ROUND(...,0) untuk nilai positif.
    df['NR'] = np.floor(nilai_sebelum_pembulatan + 0.5).astype(int)

    return df

def calculate_tk_status(df_input: pd.DataFrame) -> pd.DataFrame:
    df = df_input.copy()
    tp_cols = ['TP1', 'TP2', 'TP3', 'TP4', 'TP5']
    threshold = float(KKM)

    for tp in tp_cols:
        tk = f'TK_{tp}'
        df[tk] = df[tp].apply(lambda x: "" if x <= 0.0 or pd.isna(x) else "T" if x >= threshold else "R")

    def apply_validation_rule(row):
        filled_tps = [tp for tp in tp_cols if pd.notna(row[tp]) and row[tp] > 0.0]
        if len(filled_tps) > 0:
            all_t = all(row[tp] >= threshold for tp in filled_tps)
            if all_t:
                min_val = min([row[tp] for tp in filled_tps])
                candidates = [tp for tp in filled_tps if row[tp] == min_val]
                target_tp = candidates[0]
                for tp in filled_tps:
                    row[f'TK_{tp}'] = "T"
                row[f'TK_{target_tp}'] = "R"
        return row

    return df.apply(apply_validation_rule, axis=1)

def generate_nr_description(df_input: pd.DataFrame) -> pd.DataFrame:
    df = df_input.copy()
    tp_cols = ['TP1', 'TP2', 'TP3', 'TP4', 'TP5']
    tk_cols = [f'TK_{col}' for col in tp_cols]
    descriptions = []

    for _, row in df.iterrows():
        remidi_tps = [i + 1 for i, col in enumerate(tk_cols) if row.get(col) == 'R']
        if remidi_tps:
            tp_list = [f"TP-{i}" for i in remidi_tps]
            tp_list_str = f"{', '.join(tp_list[:-1])}, dan {tp_list[-1]}" if len(tp_list) > 1 else tp_list[0]
            description = f"Ananda perlu meningkatkan pemahaman pada materi di {tp_list_str}."
        elif row[tp_cols].sum() == 0.0:
            description = "Nilai belum diinput."
        else:
            description = "Ananda telah menunjukkan penguasaan materi yang sangat baik pada seluruh TP."
        descriptions.append(description)

    df['Deskripsi_NR'] = descriptions
    return df

# =========================================================
# HELPERS EXCEL & RUMUS VALIDASI
# =========================================================

def col_idx_to_excel(col_idx):
    col_idx += 1
    letters = ""
    while col_idx:
        col_idx, remainder = divmod(col_idx - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters

def write_form_nilai_sheet(df, mapel, semester, kelas, tp, guru, nip, writer, sheet_name):
    workbook = writer.book
    worksheet = workbook.add_worksheet(sheet_name)

    fmt_header = workbook.add_format({'border': 1, 'bold': True, 'bg_color': '#D9E1F2', 'align': 'center', 'valign': 'vcenter', 'text_wrap': True})
    fmt_border = workbook.add_format({'border': 1, 'align': 'center', 'num_format': '0.0'})
    fmt_text = workbook.add_format({'border': 1, 'align': 'left'})
    fmt_protected = workbook.add_format({'border': 1, 'bg_color': '#FFF2CC', 'align': 'center', 'num_format': '0.0', 'locked': True})
    fmt_int = workbook.add_format({'border': 1, 'bg_color': '#FFF2CC', 'align': 'center', 'num_format': '0', 'locked': True})

    TP_COLS = ['TP1', 'TP2', 'TP3', 'TP4', 'TP5']
    LM_COLS = ['LM_1', 'LM_2', 'LM_3', 'LM_4', 'LM_5']
    CORE_COLS = TP_COLS + LM_COLS + ['PTS', 'SAS', 'Avg_TP', 'Avg_LM', 'Avg_PSA', 'NR']
    
    HEADER_LABELS = ['NIS', 'NAMA SISWA', 'KELAS'] + \
                    [COLUMN_DISPLAY_MAP.get(c, c) for c in CORE_COLS] + \
                    [f"Status TP-{i+1}" for i in range(5)] + ['Deskripsi Rapor']

    worksheet.write(0, 0, 'Mata Pelajaran: ' + str(mapel))
    worksheet.write(1, 0, 'Kelas: ' + str(kelas))
    worksheet.write(2, 0, 'Semester: ' + str(semester))
    worksheet.write(3, 0, 'KKTP: ' + str(KKM))

    START_ROW = 6
    for i, label in enumerate(HEADER_LABELS):
        worksheet.write(START_ROW, i, label, fmt_header)

    idx_tp_start, idx_tp_end = 3, 7
    idx_avg_tp, idx_avg_lm, idx_avg_psa = 15, 16, 17
    idx_nr = 18
    idx_status_start = 19
    idx_desc = 24

    for r_idx in range(len(df)):
        row = START_ROW + 1 + r_idx
        excel_row = row + 1
        
        worksheet.write(row, 0, df.iloc[r_idx]['NIS'], fmt_text)
        worksheet.write(row, 1, df.iloc[r_idx]['Nama'], fmt_text)
        worksheet.write(row, 2, df.iloc[r_idx]['Kelas'], fmt_text)

        for i, col_name in enumerate(TP_COLS + LM_COLS + ['PTS', 'SAS']):
            val = df.iloc[r_idx][col_name]
