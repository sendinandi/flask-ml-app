from flask import (
    Blueprint, render_template, request, flash, 
    redirect, url_for, current_app, session, send_file  # <-- Pastikan send_file ada
)
from flask_login import current_user, login_required
from app.decorators import admin_required
from app.models import Dataset, Tab, AuditLog, AnalysisLog
from app.forms import (
    UploadDatasetForm, AddTabForm, EditDatasetForm
)
from app.extensions import db
from app import services
import os
import pandas as pd
from werkzeug.utils import secure_filename
import io  # <-- Pastikan io ada
import time

admin_bp = Blueprint('admin', __name__)

# --- ALUR BARU UPLOAD WIZARD 3-LANGKAH ---

@admin_bp.route('/upload_dataset', methods=['GET'])
@admin_required
def upload_dataset():
    """Langkah 1: Menampilkan form upload (GET)."""
    # Hapus data sesi lama jika ada
    if 'upload_data' in session:
        temp_path = session['upload_data'].get('temp_file_path')
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path) # Hapus file temp
        session.pop('upload_data', None)
        
    form = UploadDatasetForm()
    return render_template('admin/upload_dataset.html', 
                           form=form, 
                           active_tab='upload',
                           step=1)

@admin_bp.route('/upload/step2', methods=['POST'])
@admin_required
def upload_step2():
    """Langkah 1 (POST) -> Menampilkan Langkah 2 (DataFrame)."""
    form = UploadDatasetForm()
    
    if form.validate_on_submit():
        # Buat folder 'uploads/temp' jika belum ada
        temp_folder = os.path.join(os.path.dirname(current_app.root_path), 'uploads', 'temp')
        os.makedirs(temp_folder, exist_ok=True)

        file = form.file.data
        # Buat nama file unik untuk menghindari konflik
        filename = f"{int(time.time())}_{secure_filename(file.filename)}"
        temp_path = os.path.join(temp_folder, filename)
        
        try:
            file.save(temp_path)
            
            # Coba baca file untuk validasi
            df = services.get_data_from_file(temp_path)
            if df is None:
                raise Exception("Gagal membaca file CSV.")

            # Simpan semua data form dan path file temp ke session
            session['upload_data'] = {
                'name': form.name.data,
                'description': form.description.data,
                'is_multi_year': form.is_multi_year.data,
                'year_start': form.year_start.data,
                'year_end': form.year_end.data,
                'temp_file_path': temp_path,
                'original_filename': secure_filename(file.filename)
            }
            
            # Siapkan untuk Tab 2
            dataframe_html = df.head(10).to_html(classes='table table-striped table-sm')
            
            return render_template('admin/upload_dataset.html', 
                                   form=form, 
                                   active_tab='dataframe', 
                                   dataframe_html=dataframe_html,
                                   step=2)
                                   
        except Exception as e:
            flash(f'Error: {e}. Pastikan file adalah CSV yang valid.', 'danger')
            if os.path.exists(temp_path):
                os.remove(temp_path) # Hapus file temp jika gagal
            return redirect(url_for('admin.upload_dataset'))
    
    # Jika form tidak valid
    return render_template('admin/upload_dataset.html', 
                           form=form, 
                           active_tab='upload',
                           step=1)

@admin_bp.route('/upload/step3', methods=['GET'])
@login_required
def upload_step3():
    """Langkah 2 -> Menampilkan Langkah 3 (Deteksi Anomali)."""
    if 'upload_data' not in session:
        flash('Sesi upload tidak ditemukan. Silakan mulai lagi.', 'warning')
        return redirect(url_for('admin.upload_dataset'))
        
    temp_path = session['upload_data'].get('temp_file_path')
    
    try:
        df = services.get_data_from_file(temp_path)
        if df is None:
            raise Exception("Gagal membaca file CSV dari sesi.")
            
        columns = df.columns.tolist()
        form = UploadDatasetForm() 
        
        # --- PERBAIKAN DI SINI ---
        # Kita tambahkan anomaly_results_html=None secara eksplisit
        # Ini akan memaksa template untuk menampilkan blok 'if' (formulir pemilihan)
        return render_template('admin/upload_dataset.html', 
                               active_tab='anomaly', 
                               columns=columns,
                               step=3,
                               form=form,
                               anomaly_results_html=None) # <-- TAMBAHKAN BARIS INI
                               
    except Exception as e:
        flash(f'Error saat memproses file: {e}. Silakan coba upload ulang.', 'danger')
        return redirect(url_for('admin.upload_dataset'))

@admin_bp.route('/upload/run_anomaly', methods=['POST'])
@admin_required
def run_anomaly():
    """Langkah 3 (POST) -> Jalankan deteksi & tampilkan hasil."""
    if 'upload_data' not in session:
        flash('Sesi upload tidak ditemukan. Silakan mulai lagi.', 'warning')
        return redirect(url_for('admin.upload_dataset'))

    columns_list = request.form.getlist('columns_for_anomaly')
    if not columns_list:
        columns_list = None 
        
    temp_path = session['upload_data'].get('temp_file_path')
    
    try:
        df = services.get_data_from_file(temp_path) 
        if df is None:
            raise Exception("Gagal membaca file CSV dari sesi.")
        
        columns = df.columns.tolist() 
        
        anomaly_html, has_anomalies = services.run_anomaly_detection(df, columns_list) 
        
        session['upload_data']['has_anomalies'] = has_anomalies
        session.modified = True 

        form = UploadDatasetForm() 

        return render_template('admin/upload_dataset.html', 
                               active_tab='anomaly', 
                               columns=columns,
                               step=3,
                               anomaly_results_html=anomaly_html,
                               has_anomalies=has_anomalies,
                               form=form) 
                               
    except Exception as e:
        flash(f'Error saat menjalankan deteksi anomali: {e}.', 'danger')
        # JIKA GAGAL, KEMBALI KE STEP 1 (INI AMAN)
        return redirect(url_for('admin.upload_dataset'))

@admin_bp.route('/upload/finalize', methods=['POST'])
@admin_required
def finalize_upload():
    """Langkah 3 (Final Submit) -> Simpan data & file."""
    if 'upload_data' not in session:
        flash('Sesi upload tidak ditemukan. Silakan mulai lagi.', 'warning')
        return redirect(url_for('admin.upload_dataset'))
    
    upload_data = session['upload_data']
    temp_path = upload_data.get('temp_file_path')
    
    if not temp_path or not os.path.exists(temp_path):
        flash('File upload sementara tidak ditemukan. Silakan mulai lagi.', 'danger')
        return redirect(url_for('admin.upload_dataset'))
        
    # Buat folder 'uploads/permanent' jika belum ada
    permanent_folder = os.path.join(os.path.dirname(current_app.root_path), 'uploads', 'permanent')
    os.makedirs(permanent_folder, exist_ok=True)
    
    # Buat nama file permanen yang unik
    permanent_filename = f"{int(time.time())}_{upload_data.get('original_filename')}"
    permanent_path = os.path.join(permanent_folder, permanent_filename)
    
    try:
        # Pindahkan file dari temp ke permanent
        os.rename(temp_path, permanent_path)
        
        # Buat record database
        new_dataset = Dataset(
            name=upload_data['name'],
            description=upload_data['description'],
            uploaded_by=current_user.id,
            file_path=permanent_path, # Simpan path permanen
            is_multi_year=upload_data['is_multi_year'],
            year_start=upload_data['year_start'],
            year_end=upload_data['year_end']
        )
        db.session.add(new_dataset)
        db.session.commit()
        
        # Hapus sesi
        session.pop('upload_data', None)
        
        flash(f'Dataset "{new_dataset.name}" berhasil di-upload!', 'success')
        return redirect(url_for('admin.manage_datasets'))

    except Exception as e:
        flash(f'Error saat finalisasi: {e}', 'danger')
        # Jika gagal, kembalikan file ke temp (jika masih ada)
        if not os.path.exists(temp_path) and os.path.exists(permanent_path):
             os.rename(permanent_path, temp_path)
        return redirect(url_for('admin.upload_dataset'))

@admin_bp.route('/upload/cancel', methods=['GET'])
@admin_required
def cancel_upload():
    """LAnGKA 3 (Cancel) -> Hapus temp file & session."""
    if 'upload_data' in session:
        temp_path = session['upload_data'].get('temp_file_path')
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path) # Hapus file temp
        session.pop('upload_data', None)
    
    flash('Upload dibatalkan.', 'info')
    return redirect(url_for('admin.upload_dataset'))


# --- RUTE LAINNYA (Manajemen Dataset & Tab) ---

@admin_bp.route('/manage_datasets')
@admin_required
def manage_datasets():
    # ... (KODE ANDA DARI SEBELUMNYA, TIDAK BERUBAH) ...
    datasets = Dataset.query.order_by(Dataset.created_at.desc()).all()
    return render_template('admin/manage_datasets.html', datasets=datasets)

@admin_bp.route('/edit_dataset/<int:dataset_id>', methods=['GET', 'POST'])
@admin_required
def edit_dataset(dataset_id):
    # ... (KODE ANDA DARI SEBELUMNYA, TIDAK BERUBAH) ...
    dataset = Dataset.query.get_or_404(dataset_id)
    form = EditDatasetForm(obj=dataset) 
    if form.validate_on_submit():
        dataset.name = form.name.data
        dataset.description = form.description.data
        dataset.is_multi_year = form.is_multi_year.data
        dataset.year_start = form.year_start.data
        dataset.year_end = form.year_end.data
        db.session.commit()
        flash(f'Dataset "{dataset.name}" berhasil diperbarui.', 'success')
        return redirect(url_for('admin.manage_datasets'))
    return render_template('admin/edit_dataset.html', form=form, dataset=dataset)

@admin_bp.route('/delete_dataset/<int:dataset_id>', methods=['POST'])
@admin_required
def delete_dataset(dataset_id):
    # ... (KODE ANDA DARI SEBELUMNYA, TIDAK BERUBAH) ...
    dataset = Dataset.query.get_or_404(dataset_id)
    file_path = dataset.file_path
    dataset_name = dataset.name
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
        db.session.delete(dataset)
        db.session.commit()
        flash(f'Dataset "{dataset_name}" dan file terkait telah berhasil dihapus.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Terjadi kesalahan saat menghapus dataset: {e}', 'danger')
    return redirect(url_for('admin.manage_datasets'))

@admin_bp.route('/export_dataset/<int:dataset_id>/<string:format>')
@admin_required
def export_dataset(dataset_id, format):
    """
    Mengekspor dataset yang ada ke CSV atau Excel, 
    dan mencatatnya ke log audit.
    """
    dataset = Dataset.query.get_or_404(dataset_id)
    
    try:
        # 1. Muat file data asli ke pandas
        df = services.get_data_from_file(dataset.file_path)
        if df is None:
            flash('Gagal membaca file data untuk ekspor.', 'danger')
            return redirect(url_for('admin.manage_datasets'))

        # 2. Siapkan nama file untuk di-download
        filename = secure_filename(dataset.name.replace(' ', '_'))
        
        buffer = io.BytesIO()

        # 3. Tentukan format file
        if format == 'csv':
            # Ekspor ke CSV dalam memori
            df.to_csv(buffer, index=False, encoding='utf-8')
            buffer.seek(0)
            mimetype = 'text/csv'
            download_name = f'{filename}.csv'

        elif format == 'excel':
            # Ekspor ke Excel dalam memori
            with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                df.to_excel(writer, index=False, sheet_name='Data')
            buffer.seek(0) # Pindahkan pointer ke awal file
            mimetype = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            download_name = f'{filename}.xlsx'
            
        else:
            flash('Format ekspor tidak valid.', 'danger')
            return redirect(url_for('admin.manage_datasets'))

        # 4. TAMBAHKAN LOG AUDIT (Sesuai permintaan Anda)
        log_entry = AuditLog(
            user_id=current_user.id,
            action='DOWNLOAD_DATASET',
            details=f"User '{current_user.name}' mengunduh '{dataset.name}' sebagai {format}."
        )
        db.session.add(log_entry)
        db.session.commit()
        # --- AKHIR LOG ---

        # 5. Kirim file ke user
        return send_file(
            buffer,
            mimetype=mimetype,
            as_attachment=True,
            download_name=download_name
        )

    except Exception as e:
        db.session.rollback() # Batalkan commit log jika pengiriman file gagal
        flash(f'Error saat ekspor: {e}', 'danger')
        return redirect(url_for('admin.manage_datasets'))

@admin_bp.route('/manage_tabs', methods=['GET', 'POST'])
@admin_required
def manage_tabs():
    # ... (KODE ANDA DARI SEBELUMNYA, TIDAK BERUBAH) ...
    form = AddTabForm()
    if form.validate_on_submit():
        existing_tab = Tab.query.filter_by(name=form.name.data).first()
        if existing_tab:
            flash('Nama tab sudah ada.', 'danger')
        else:
            new_tab = Tab(name=form.name.data, user_id=current_user.id)
            db.session.add(new_tab)
            db.session.commit()
            flash('Tab baru berhasil ditambahkan.', 'success')
        return redirect(url_for('admin.manage_tabs'))
    tabs = Tab.query.order_by(Tab.id).all()
    return render_template('admin/manage_tabs.html', tabs=tabs, form=form)

@admin_bp.route('/tabs/delete/<int:id>', methods=['POST'])
@admin_required
def delete_tab(id):
    # ... (KODE ANDA DARI SEBELUMNYA, TIDAK BERUBAH) ...
    tab = Tab.query.get_or_404(id)
    if tab.name in ('Prediktif', 'Diagnostik', 'Preskriptif', 'Deskriptif'):
        flash('Tab sistem tidak dapat dihapus.', 'danger')
        return redirect(url_for('admin.manage_tabs'))
    db.session.delete(tab)
    db.session.commit()
    flash(f'Tab "{tab.name}" berhasil dihapus.', 'success')
    return redirect(url_for('admin.manage_tabs'))

@admin_bp.route('/audit_log')
@admin_required
def audit_log():
    """Menampilkan halaman audit trail."""
    logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(100).all()
    return render_template('admin/audit_log.html', logs=logs)

@admin_bp.route('/analysis_log')
@admin_required
def analysis_log():
    """Menampilkan halaman log riwayat analisis."""
    # Ambil 100 log terbaru
    logs = AnalysisLog.query.order_by(AnalysisLog.created_at.desc()).limit(100).all()
    return render_template('admin/analysis_log.html', logs=logs)