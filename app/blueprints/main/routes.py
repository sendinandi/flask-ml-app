from flask import Blueprint, render_template, request, jsonify, current_app
from flask_login import login_required, current_user
from app.models import Dataset, Tab, AnalysisLog # <-- Tambahkan AnalysisLog
from app.extensions import db # <-- Tambahkan db
from app import services
import os
from werkzeug.utils import secure_filename
import pandas as pd

main_bp = Blueprint('main', __name__)

@main_bp.route('/welcome')
@login_required
def welcome():
    """Halaman selamat datang setelah login."""
    return render_template('dashboard/welcome.html', title='Selamat Datang')

@main_bp.route('/dashboard')
@login_required
def dashboard():
    if current_user.has_role('Admin') or current_user.has_role('Pimpinan'):
        # Admin & Pimpinan bisa lihat semua (termasuk 'rahasia')
        datasets = Dataset.query.all()
    elif current_user.has_role('OPD'):
        # OPD bisa lihat 'publik' dan 'terbatas'
        datasets = Dataset.query.filter(
            Dataset.permission_level.in_(['publik', 'terbatas'])
        ).all()
    else:
        # User biasa (jika ada) hanya lihat 'publik'
        datasets = Dataset.query.filter_by(permission_level='publik').all()
    # --- AKHIR LOGIKA BARU ---

    tabs = Tab.query.order_by(Tab.id).all()
    return render_template('dashboard/dashboard.html', datasets=datasets, tabs=tabs)

@main_bp.route('/dashboard/get_columns/<int:dataset_id>')
@login_required
def get_columns(dataset_id):
    """
    Mengambil kolom, deskripsi, plot EDA, DAN rekomendasi analisis.
    """
    try:
        dataset = Dataset.query.get_or_404(dataset_id)
        df = services.get_data_from_file(dataset.file_path)
        if df is None:
            return jsonify({'error': 'Gagal memuat file dataset.'}), 500
        
        results = {}
        
        # 1. Ambil daftar kolom
        results['columns'] = df.columns.tolist()
        
        # 2. Ambil analisis deskriptif
        data_summary = df.describe().to_string()
        results['descriptive_result'] = services.get_groq_description(data_summary)
        
        # 3. Hasilkan plot EDA
        results['correlation_plot'] = services.generate_correlation_heatmap(df)
        results['distribution_plot'] = services.generate_distribution_plots(df)

        # 4. Ambil REKOMENDASI ANALISIS (BARU)
        results['recommendations'] = services.get_analysis_recommendation(df)

        return jsonify(results)
        
    except Exception as e:
        # Jika gagal, setidaknya kirim error
        error_message = f"Error saat analisis otomatis: {e}"
        return jsonify({
            'columns': [],
            'descriptive_result': error_message,
            'correlation_plot': None,
            'distribution_plot': None,
            'recommendations': [f"**Error**: {error_message}"],
            'error': error_message
        }), 500

# --- API Endpoints untuk Tab Dashboard ---
# --- RUTE BARU UNTUK PREDIKSI SEDERHANA ---
# 1. RUTE PREDIKSI SEDERHANA (JSON Input)
@main_bp.route('/dashboard/run_simple_predictive', methods=['POST'])
@login_required
def run_simple_predictive():
    try:
        data = request.json
        dataset_id = data.get('dataset_id')
        time_col = data.get('time_col')
        target_col = data.get('target_col')
        periods = int(data.get('periods'))

        if not all([dataset_id, time_col, target_col, periods]):
            return jsonify({'error': 'Data tidak lengkap.'}), 400

        dataset = Dataset.query.get_or_404(dataset_id)
        df = services.get_data_from_file(dataset.file_path)
        
        # Panggil service untuk prediksi sederhana (misal LSTM yang sudah dilatih)
        chart_data = services.run_simple_lstm_inference(df, time_col, target_col, periods)
        # ATAU jika pakai regresi sederhana:
        # chart_data = services.run_simple_regression_for_chart(df, time_col, target_col, periods)

        # Log
        log_entry = AnalysisLog(
            user_id=current_user.id,
            dataset_id=dataset_id,
            analysis_type='PREDICTIVE_SIMPLE',
            parameters=data
        )
        db.session.add(log_entry)
        db.session.commit()
        
        return jsonify(chart_data)

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


# 2. RUTE PREDIKSI MULTIVARIAT / VAR (FormData Input)
@main_bp.route('/dashboard/run_predictive', methods=['POST'])
@login_required
def run_predictive():
    try:
        # Ambil file dan data form
        if 'other_vars_file' not in request.files:
            return jsonify({'error': 'File Variabel Lain (X) tidak ditemukan.'}), 400
        
        file_other = request.files['other_vars_file']
        dataset_id = request.form.get('dataset_id')
        join_col = request.form.get('join_col')
        target_col = request.form.get('target_col')
        periods_to_predict = int(request.form.get('periods'))

        # ... (Validasi dataset & file) ...
        dataset_main = Dataset.query.get(dataset_id)
        df_main = services.get_data_from_file(dataset_main.file_path)
        
        try:
            df_other = pd.read_csv(file_other) if file_other.filename.endswith('.csv') else pd.read_excel(file_other)
        except Exception as e:
            return jsonify({'error': f'Gagal membaca file: {e}'}), 500

        # Deteksi kolom otomatis (selain join_col)
        other_vars_list = [col for col in df_other.columns if col.lower() != join_col.lower()]

        # Merge
        df_merged = pd.merge(
            df_main[[join_col, target_col]],
            df_other[[join_col] + other_vars_list],
            on=join_col,
            how='inner'
        )

        if df_merged.empty:
             return jsonify({'error': 'Data merge kosong.'}), 400

        # Panggil Service VAR
        chart_data = services.run_var_forecasting(
            df_merged, join_col, target_col, other_vars_list, periods_to_predict
        )
        
        # Log
        log_entry = AnalysisLog(
            user_id=current_user.id,
            dataset_id=dataset_id,
            analysis_type='PREDICTIVE_VAR_MERGED',
            parameters={'join': join_col, 'target': target_col, 'others': other_vars_list}
        )
        db.session.add(log_entry)
        db.session.commit()

        if 'error' in chart_data: return jsonify(chart_data), 500
        return jsonify(chart_data)

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@main_bp.route('/dashboard/run_diagnostic', methods=['POST'])
@login_required
def run_diagnostic():
    """
    Membandingkan Dataset Rill vs Target dan menghitung Korelasi.
    """
    try:
        # 1. Ambil Data dari Form (Sama seperti sebelumnya)
        dataset_id = request.form.get('dataset_real_id')
        join_col = request.form.get('join_col')
        compare_col = request.form.get('compare_col')
        
        if 'target_file' not in request.files:
            return jsonify({'error': 'File target tidak ditemukan.'}), 400
        file_target = request.files['target_file']

        if not all([dataset_id, join_col, compare_col, file_target.filename != '']):
            return jsonify({'error': 'Mohon lengkapi semua form.'}), 400

        # 2. Muat & 3. Baca File (Sama seperti sebelumnya)
        dataset_rill = Dataset.query.get(dataset_id)
        df_rill = services.get_data_from_file(dataset_rill.file_path)
        if df_rill is None: return jsonify({'error': 'Gagal memuat data Rill.'}), 500

        try:
            df_target = pd.read_csv(file_target) if file_target.filename.endswith('.csv') else pd.read_excel(file_target)
        except Exception as e:
            return jsonify({'error': f'Gagal membaca file Target: {e}'}), 500

        # 4. Validasi Kolom (Sama seperti sebelumnya)
        if join_col not in df_rill.columns or join_col not in df_target.columns:
            return jsonify({'error': f"Kolom Join '{join_col}' tidak ditemukan di salah satu file."}), 400
        if compare_col not in df_rill.columns or compare_col not in df_target.columns:
            return jsonify({'error': f"Kolom Banding '{compare_col}' tidak ditemukan di salah satu file."}), 400

        # 5. Konversi ke Numerik (Sama seperti sebelumnya)
        try:
            df_rill[compare_col] = pd.to_numeric(df_rill[compare_col], errors='coerce')
            df_target[compare_col] = pd.to_numeric(df_target[compare_col], errors='coerce')
        except Exception as e:
            return jsonify({'error': f"Gagal mengonversi kolom '{compare_col}' ke angka: {e}"}), 400

        # 6. Merge Data (Sama seperti sebelumnya)
        df_merge = pd.merge(
            df_rill[[join_col, compare_col]],
            df_target[[join_col, compare_col]],
            on=join_col,
            how='inner',
            suffixes=('_Rill', '_Target')
        )
        
        if df_merge.empty:
            return jsonify({'error': f"Tidak ada data yang cocok (irisan) berdasarkan kolom '{join_col}'."}), 400
            
        df_merge = df_merge.sort_values(by=join_col)

        # --- 7a. HITUNG KORELASI (BARU) ---
        rill_data = df_merge[f'{compare_col}_Rill']
        target_data = df_merge[f'{compare_col}_Target']
        
        correlation = rill_data.corr(target_data)
        
        # Buat Penjelasan Otomatis
        if pd.isna(correlation):
            corr_explanation = "Data tidak cukup atau varians nol, korelasi tidak dapat dihitung."
        else:
            corr_val = float(correlation)
            if corr_val > 0.8:
                status = "Sangat Kuat (Positif)"
                desc = "Realisasi sangat sejalan dengan Target. Kinerja sangat terprediksi sesuai rencana."
                color_class = "alert-success"
            elif corr_val > 0.5:
                status = "Cukup Kuat (Positif)"
                desc = "Realisasi umumnya mengikuti tren Target, meski ada beberapa penyimpangan."
                color_class = "alert-info"
            elif corr_val > 0.2:
                status = "Lemah (Positif)"
                desc = "Ada sedikit kesamaan tren, namun Realisasi sering meleset dari pola Target."
                color_class = "alert-warning"
            elif corr_val > -0.2:
                status = "Tidak Ada Korelasi"
                desc = "Pola Realisasi acak dan tidak mengikuti pola Target sama sekali."
                color_class = "alert-secondary"
            else:
                status = "Negatif (Berlawanan)"
                desc = "Aneh! Saat Target naik, Realisasi justru cenderung turun (atau sebaliknya)."
                color_class = "alert-danger"

            corr_explanation = f"""
                <h5 class="alert-heading">Analisis Korelasi: {status}</h5>
                <p class="mb-0">Nilai Koefisien Korelasi: <strong>{corr_val:.2f}</strong></p>
                <hr>
                <p class="mb-0">{desc}</p>
            """

        # 7b. Siapkan Data Grafik
        chart_data = {
            'labels': df_merge[join_col].tolist(),
            'datasets': [
                {
                    'label': f'{compare_col} (Realisasi)',
                    'data': rill_data.tolist(),
                    'borderColor': 'rgb(54, 162, 235)',
                    'backgroundColor': 'rgba(54, 162, 235, 0.5)',
                    'tension': 0.1
                },
                {
                    'label': f'{compare_col} (Target)',
                    'data': target_data.tolist(),
                    'borderColor': 'rgb(255, 99, 132)',
                    'backgroundColor': 'rgba(255, 99, 132, 0.5)',
                    'tension': 0.1,
                    'borderDash': [5, 5]
                }
            ]
        }

        # 8. Log & Return (Tambahkan 'correlation_text' dan 'color_class')
        log_entry = AnalysisLog(
            user_id=current_user.id,
            dataset_id=dataset_id,
            analysis_type='DIAGNOSTIC_COMPARE',
            parameters={'join': join_col, 'compare': compare_col}
        )
        db.session.add(log_entry)
        db.session.commit()

        return jsonify({
            'graph_data': chart_data, 
            'correlation_text': corr_explanation,
            'color_class': color_class if not pd.isna(correlation) else "alert-secondary"
        })

    except Exception as e:
        db.session.rollback()
        print(f"Error Diagnostic: {e}")
        return jsonify({'error': str(e)}), 500


@main_bp.route('/dashboard/run_prescriptive', methods=['POST'])
@login_required
def run_prescriptive():
    data = request.json
    dataset_id = data.get('dataset_id')
    user_prompt = data.get('prompt', '')

    if not dataset_id:
        return jsonify({'error': 'Silakan pilih dataset terlebih dahulu.'}), 400
        
    dataset = Dataset.query.get(dataset_id)
    df = services.get_data_from_file(dataset.file_path)
    if df is None:
        return jsonify({'error': 'Gagal memuat file dataset.'}), 500
    
    # Buat ringkasan data untuk dikirim ke Groq
    data_summary = df.describe().to_string()
    
    recommendation = services.get_groq_prescription(data_summary, user_prompt)
    return jsonify({'recommendation': recommendation})


@main_bp.route('/dashboard/run_descriptive', methods=['POST'])
@login_required
def run_descriptive():
    data = request.json
    dataset_id = data.get('dataset_id')
    
    if not dataset_id:
        return jsonify({'error': 'Silakan pilih dataset terlebih dahulu.'}), 400
        
    dataset = Dataset.query.get(dataset_id)
    df = services.get_data_from_file(dataset.file_path)
    if df is None:
        return jsonify({'error': 'Gagal memuat file dataset.'}), 500

    # Buat ringkasan statistik (df.describe())
    data_summary = df.describe().to_string()
    
    description = services.get_groq_description(data_summary)
    return jsonify({'description': description})

@main_bp.route('/insight/<int:dataset_id>')
@login_required
def insight(dataset_id):
    """
    Halaman khusus untuk Deep Dive Analytics (EDA, Clustering, Time Series).
    """
    dataset = Dataset.query.get_or_404(dataset_id)
    
    # Kita kirim dataset ke template agar bisa dipakai ID dan Namanya
    return render_template('dashboard/insight.html', dataset=dataset)

@main_bp.route('/dashboard/get_timeseries/<int:dataset_id>')
@login_required
def get_timeseries(dataset_id):
    """Mengambil analisis Time Series (Chart & Dekomposisi)."""
    try:
        dataset = Dataset.query.get_or_404(dataset_id)
        df = services.get_data_from_file(dataset.file_path)
        
        if df is None:
            return jsonify({'error': 'Gagal memuat file.'}), 500

        results = services.generate_timeseries_analysis(df)
        
        if 'error' in results:
            return jsonify(results), 400
            
        return jsonify(results)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@main_bp.route('/dashboard/get_clustering/<int:dataset_id>')
@login_required
def get_clustering(dataset_id):
    """Mengambil analisis Clustering."""
    try:
        dataset = Dataset.query.get_or_404(dataset_id)
        df = services.get_data_from_file(dataset.file_path)
        
        if df is None:
            return jsonify({'error': 'Gagal memuat file.'}), 500

        # Jalankan clustering (Default 3 cluster)
        results = services.generate_clustering_analysis(df, n_clusters=3)
        
        if 'error' in results:
            return jsonify(results), 400
            
        return jsonify(results)
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500