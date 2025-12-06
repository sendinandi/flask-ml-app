import pandas as pd
import numpy as np
import pandas as pd
import numpy as np
import joblib
from tensorflow.keras.models import load_model
from sklearn.preprocessing import MinMaxScaler
from groq import Groq
import os
import io
import base64
from statsmodels.tsa.api import VAR
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import IsolationForest
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense
import matplotlib
from matplotlib.figure import Figure
matplotlib.use('Agg')  # <-- BARIS INI WAJIB ADA SEBELUM import pyplot
import matplotlib.pyplot as plt
import seaborn as sns
from statsmodels.tsa.seasonal import seasonal_decompose
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler

# Inisialisasi Klien Groq
# Pastikan GROQ_API_KEY ada di file .env Anda
try:
    client_groq = Groq(api_key=os.environ.get("GROQ_API_KEY"))
except Exception as e:
    print(f"Peringatan: Groq Error: {e}")
    client_groq = None

# Muat Model "Juara" dari file (Pastikan file ada di folder model_files)
try:
    GLOBAL_MODEL_LSTM = load_model('model_files/model_lstm.keras')
    print(">>> Model LSTM berhasil dimuat.")
except Exception as e:
    print(f"PERINGATAN: Gagal memuat model LSTM: {e}")
    GLOBAL_MODEL_LSTM = None

try:
    GLOBAL_MODEL_ISO = joblib.load('model_files/model_isolation_forest.pkl')
    print(">>> Model Isolation Forest berhasil dimuat.")
except Exception as e:
    print(f"PERINGATAN: Gagal memuat model Isolation Forest: {e}")
    GLOBAL_MODEL_ISO = None

# --- Fungsi Utilitas Data ---

def get_data_from_file(file_path):
    """Membaca file (csv atau excel) dan mengembalikannya sebagai DataFrame pandas."""
    try:
        if file_path.endswith('.csv'):
            df = pd.read_csv(file_path)
        elif file_path.endswith(('.xls', '.xlsx')):
            df = pd.read_excel(file_path)
        else:
            print(f"Format file tidak didukung: {file_path}")
            return None
        
        # Konversi kolom 'Tahun' atau 'Tanggal' jika ada (Ini boleh tetap ada)
        if 'Tahun' in df.columns:
            df['Tahun'] = pd.to_numeric(df['Tahun'], errors='coerce').fillna(0).astype(int)
        elif 'Tanggal' in df.columns:
            df['Tanggal'] = pd.to_datetime(df['Tanggal'], errors='coerce')
        
        # --- BLOK YANG KITA HAPUS ---
        # Hapus semua 'cols_to_force_numeric' dari sini.
        # --- AKHIR BLOK ---

        return df
        
    except Exception as e:
        print(f"Error membaca file: {e}")
        return None

# --- Fungsi Analisis Prediktif ---

def run_linear_regression(df, target_column='Penjualan', years_to_predict=1):
    """
    Menjalankan regresi linear sederhana pada data.
    Asumsi: df memiliki kolom 'Tahun' dan 'target_column'.
    """
    print(f"Menjalankan Regresi Linear untuk {len(df)} tahun data...")
    try:
        # 1. Siapkan data
        df = df.dropna(subset=['Tahun', target_column])
        X = df[['Tahun']]
        y = df[target_column]

        # 2. Buat dan latih model
        model = LinearRegression()
        model.fit(X, y)

        # 3. Prediksi untuk tahun berikutnya
        last_year = df['Tahun'].max()
        prediction_years = np.array([last_year + i for i in range(1, years_to_predict + 2)]).reshape(-1, 1)
        predictions = model.predict(prediction_years)
        
        # Kembalikan prediksi untuk tahun depan
        return f"Prediksi {target_column} untuk tahun {prediction_years[0][0]}: {predictions[0]:.2f}"
    
    except Exception as e:
        print(f"Error Regresi Linear: {e}")
        return f"Error saat menjalankan regresi: {e}"

def _create_lstm_sequences(data, n_steps):
    """Helper function untuk membuat sekuens data LSTM."""
    X, y = [], []
    for i in range(len(data)):
        end_ix = i + n_steps
        if end_ix > len(data)-1:
            break
        seq_x, seq_y = data[i:end_ix], data[end_ix]
        X.append(seq_x)
        y.append(seq_y)
    return np.array(X), np.array(y)

def run_lstm(df, target_column='Penjualan', n_steps=3, epochs=100):
    """
    Menjalankan model LSTM sederhana pada data.
    Asumsi: df memiliki 'target_column' yang ingin diprediksi.
    """
    print(f"Menjalankan LSTM untuk {len(df)} tahun data...")
    try:
        # 1. Ambil data target dan scale
        data = df[target_column].values.reshape(-1, 1)
        scaler = MinMaxScaler(feature_range=(0, 1))
        scaled_data = scaler.fit_transform(data)

        # 2. Buat sekuens
        X, y = _create_lstm_sequences(scaled_data, n_steps)
        
        # 3. Reshape untuk LSTM [samples, timesteps, features]
        n_features = 1
        X = X.reshape((X.shape[0], X.shape[1], n_features))

        # 4. Bangun model LSTM
        model = Sequential()
        model.add(LSTM(50, activation='relu', input_shape=(n_steps, n_features)))
        model.add(Dense(1))
        model.compile(optimizer='adam', loss='mse')

        # 5. Latih model
        model.fit(X, y, epochs=epochs, verbose=0)

        # 6. Buat prediksi
        # Ambil 'n_steps' data terakhir untuk memprediksi data berikutnya
        x_input = scaled_data[-n_steps:].reshape((1, n_steps, n_features))
        y_pred_scaled = model.predict(x_input, verbose=0)
        
        # 7. Kembalikan ke skala asli
        y_pred = scaler.inverse_transform(y_pred_scaled)
        
        last_year = df['Tahun'].max() if 'Tahun' in df.columns else 'data berikutnya'
        return f"Prediksi LSTM {target_column} untuk {last_year + 1}: {y_pred[0][0]:.2f}"

    except Exception as e:
        print(f"Error LSTM: {e}")
        return f"Error saat menjalankan LSTM: {e}"
    
def run_regression_for_chart(df, time_col, target_col, years_to_predict):
    """
    Menjalankan Regresi Linear dan mengembalikan data untuk chart.
    """
    try:
        # 1. Siapkan data
        df = df.dropna(subset=[time_col, target_col])
        X_train = df[[time_col]]
        y_train = df[target_col]

        # 2. Latih model
        model = LinearRegression()
        model.fit(X_train, y_train)

        # 3. Buat data prediksi
        last_year = df[time_col].max()
        # Buat array untuk tahun-tahun prediksi
        X_future = np.array([last_year + i for i in range(1, years_to_predict + 1)]).reshape(-1, 1)
        y_future = model.predict(X_future)
        
        # 4. Kembalikan data dalam format yang ramah Chart.js
        return {
            'historical_labels': X_train[time_col].tolist(),
            'historical_data': y_train.tolist(),
            'future_labels': X_future.flatten().tolist(),
            'future_data': y_future.tolist(),
            'model_used': 'Regresi Linear'
        }
    except Exception as e:
        print(f"Error Regresi Chart: {e}")
        return {'error': str(e)}

def run_lstm_for_chart(df, target_col, periods_to_predict, n_steps=3):
    """
    Menjalankan LSTM dan mengembalikan data untuk chart.
    """
    try:
        # 1. Ambil data target dan scale
        data = df[target_col].values.reshape(-1, 1)
        scaler = MinMaxScaler(feature_range=(0, 1))
        scaled_data = scaler.fit_transform(data)

        # 2. Buat sekuens
        X, y = _create_lstm_sequences(scaled_data, n_steps) # Gunakan helper dari service lama
        
        n_features = 1
        X = X.reshape((X.shape[0], X.shape[1], n_features))

        # 4. Bangun & Latih model
        model = Sequential()
        model.add(LSTM(50, activation='relu', input_shape=(n_steps, n_features)))
        model.add(Dense(1))
        model.compile(optimizer='adam', loss='mse')
        model.fit(X, y, epochs=100, verbose=0)

        # 6. Buat prediksi (walk-forward)
        future_predictions_scaled = []
        # Ambil 'n_steps' data terakhir untuk memulai prediksi
        current_input = scaled_data[-n_steps:].reshape((1, n_steps, n_features))
        
        for _ in range(periods_to_predict):
            # Dapatkan prediksi
            pred_scaled = model.predict(current_input, verbose=0)
            future_predictions_scaled.append(pred_scaled[0][0])
            
            # Update input untuk prediksi berikutnya
            # Hapus data pertama, tambahkan prediksi baru di akhir
            new_input = np.append(current_input[0][1:], pred_scaled, axis=0)
            current_input = new_input.reshape((1, n_steps, n_features))
        
        # 7. Kembalikan ke skala asli
        y_future = scaler.inverse_transform(np.array(future_predictions_scaled).reshape(-1, 1))
        
        # 8. Siapkan label (Asumsi data berurutan, misal per tahun)
        historical_labels = list(range(1, len(data) + 1))
        last_period = len(data)
        future_labels = list(range(last_period + 1, last_period + periods_to_predict + 1))
        
        return {
            'historical_labels': historical_labels,
            'historical_data': data.flatten().tolist(),
            'future_labels': future_labels,
            'future_data': y_future.flatten().tolist(),
            'model_used': 'LSTM'
        }
    except Exception as e:
        print(f"Error LSTM Chart: {e}")
        return {'error': str(e)}

# --- Fungsi Analisis Lain ---

def run_anomaly_detection(df, columns=None):
    """
    Menjalankan Isolation Forest.
    Mengembalikan tuple: (results_html, has_anomalies_flag)
    """
    print(f"Mendeteksi anomali pada kolom: {columns}")
    try:
        if not columns:
            numeric_cols = df.select_dtypes(include=np.number).columns.tolist()
            if not numeric_cols:
                return ("Tidak ada kolom numerik untuk dideteksi.", False)
            data_to_check = df[numeric_cols].fillna(0)
        else:
            valid_columns = [col for col in columns if col in df.columns]
            if not valid_columns:
                return (f"Kolom {columns} tidak ditemukan di dataset.", False)
            data_to_check = df[valid_columns].fillna(0)
            
        model = IsolationForest(contamination=0.05, random_state=42)
        model.fit(data_to_check)
        
        df['anomaly'] = model.predict(data_to_check)
        
        anomalies = df[df['anomaly'] == -1]
        
        if anomalies.empty:
            return ("<div class='alert alert-success'>Tidak ada anomali yang terdeteksi.</div>", False)
        
        # Jika ada anomali
        results_html = anomalies.to_html(classes='table table-sm table-danger')
        return (results_html, True) # Mengembalikan HTML dan flag True

    except Exception as e:
        print(f"Error Deteksi Anomali: {e}")
        return (f"<div class='alert alert-danger'>Error saat deteksi anomali: {e}</div>", False)


def get_groq_prescription(data_summary, user_prompt=""):
    """Mendapatkan rekomendasi preskriptif dari Groq."""
    if not client_groq:
        return "Layanan Groq AI tidak terkonfigurasi (API Key hilang)."
        
    system_prompt = "Anda adalah asisten data science. Tugas Anda adalah memberikan rekomendasi preskriptif (langkah aksi) berdasarkan ringkasan data. Berikan 3-5 poin rekomendasi yang jelas dan dapat ditindaklanjuti."
    final_prompt = f"""
    Berdasarkan ringkasan data berikut:
    ---
    {data_summary}
    ---
    Dan mempertimbangkan permintaan pengguna: "{user_prompt}"

    Apa 5 rekomendasi preskriptif utama Anda?
    """
    
    try:
        completion = client_groq.chat.completions.create(
            # --- UBAH BARIS INI ---
            model="llama-3.1-8b-instant",
            # --------------------
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": final_prompt}
            ],
            temperature=0.7,
        )
        return completion.choices[0].message.content
    except Exception as e:
        print(f"Error Groq (Preskriptif): {e}")
        return f"Error saat menghubungi Groq AI: {e}"

def get_groq_description(data_summary):
    """Mendapatkan deskripsi data dari Groq."""
    if not client_groq:
        return "Layanan Groq AI tidak terkonfigurasi (API Key hilang)."

    system_prompt = "Anda adalah seorang analis data. Tugas Anda adalah memberikan deskripsi naratif yang mudah dipahami (deskriptif) dari sebuah ringkasan data statistik (output dari df.describe())."
    final_prompt = f"""
    Berikut adalah ringkasan statistik (df.describe()) dari sebuah dataset:
    ---
    {data_summary}
    ---
    Tolong jelaskan apa arti dari data ini dalam 2 paragraf singkat. Fokus pada temuan menarik seperti rata-rata (mean), standar deviasi (std), dan rentang (min/max).
    """

    try:
        completion = client_groq.chat.completions.create(
            # --- UBAH BARIS INI ---
            model="llama-3.1-8b-instant",
            # --------------------
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": final_prompt}
            ],
            temperature=0.5,
        )
        return completion.choices[0].message.content
    except Exception as e:
        print(f"Error Groq (Deskriptif): {e}")
        return f"Error saat menghubungi Groq AI: {e}"

# --- FUNGSI HELPER BARU UNTUK KONVERSI PLOT ---
def _plot_to_base64(fig):
    """Mengonversi objek 'Figure' Matplotlib ke string Base64."""
    try:
        buf = io.BytesIO()
        fig.savefig(buf, format='png', bbox_inches='tight')
        plt.close(fig) # Penting: Tutup figure
        data = base64.b64encode(buf.getbuffer()).decode('ascii')
        return f"data:image/png;base64,{data}"
    except Exception as e:
        print(f"Error konversi plot: {e}")
        try: plt.close(fig)
        except: pass
        return None

# --- FUNGSI EDA BARU ---

def generate_correlation_heatmap(df):
    """Membuat heatmap korelasi (Optimized)."""
    try:
        # OPTIMASI: Jika data > 1000 baris, ambil sampel saja biar cepat
        if len(df) > 1000:
            df = df.sample(n=1000, random_state=42)

        df_converted = df.apply(pd.to_numeric, errors='coerce')
        df_numeric = df_converted.dropna(axis=1, how='all') 
        
        if df_numeric.shape[1] < 2: return None

        # Gunakan Figure Object (Thread Safe)
        fig = Figure(figsize=(10, 8))
        ax = fig.subplots()
        
        sns.heatmap(df_numeric.fillna(0).corr(), annot=True, cmap='coolwarm', fmt='.2f', ax=ax)
        ax.set_title('Correlation Matrix Heatmap')
        
        return _plot_to_base64(fig)
        
    except Exception as e:
        print(f"Error heatmap: {e}")
        return None

def generate_distribution_plots(df):
    """Membuat histogram otomatis (Optimized)."""
    try:
        # OPTIMASI: Sample data jika terlalu besar
        if len(df) > 1000:
            df = df.sample(n=1000, random_state=42)

        df_converted = df.apply(pd.to_numeric, errors='coerce')
        df_numeric = df_converted.dropna(axis=1, how='all')

        num_cols = min(df_numeric.shape[1], 4)
        if num_cols == 0: return None

        # Atur Grid
        nrows = 1 if num_cols <= 2 else 2
        ncols = num_cols if num_cols <= 2 else 2
        figsize = (12, 5) if nrows == 1 else (12, 10)

        fig = Figure(figsize=figsize)
        axes = fig.subplots(nrows=nrows, ncols=ncols)
        
        if num_cols > 1: axes = axes.flatten()
        else: axes = [axes]

        fig.suptitle('Distribusi Kolom Numerik (Sample)', fontsize=16)

        for i, col in enumerate(df_numeric.columns[:num_cols]):
            sns.histplot(df_numeric[col].fillna(0), kde=True, ax=axes[i])
            axes[i].set_title(f'Distribusi {col}')

        fig.tight_layout(rect=[0, 0.03, 1, 0.95])
        return _plot_to_base64(fig)

    except Exception as e:
        print(f"Error plot distribusi: {e}")
        return None
    
# --- FUNGSI BARU UNTUK PREDIKSI SEDERHANA ---
def run_simple_regression_for_chart(df, time_col, target_col, periods_to_predict):
    """
    Melatih Regresi Linear HANYA pada 1 variabel (Waktu) dan 1 target.
    """
    try:
        # 1. Siapkan data
        df_simple = df[[time_col, target_col]].copy()
        df_simple[time_col] = pd.to_numeric(df_simple[time_col], errors='coerce')
        df_simple[target_col] = pd.to_numeric(df_simple[target_col], errors='coerce')
        df_simple = df_simple.dropna()

        if df_simple.empty:
            return {'error': 'Data tidak valid untuk regresi sederhana (setelah membersihkan non-numerik).'}

        X_train = df_simple[[time_col]]
        y_train = df_simple[target_col]

        # 2. Latih Model
        model = LinearRegression()
        model.fit(X_train, y_train)

        # 3. Prediksi Masa Depan
        last_year = int(X_train[time_col].max())
        X_future = np.array([last_year + i for i in range(1, periods_to_predict + 1)]).reshape(-1, 1)
        y_future = model.predict(X_future)
        
        # 4. Dapatkan Rekomendasi Groq
        prompt = f"""
        Saya menjalankan regresi linear sederhana pada data '{target_col}' berdasarkan '{time_col}'.
        Data historis terakhir adalah {y_train.iloc[-1]:.2f} di tahun {last_year}.
        Prediksi untuk {X_future[0][0]} adalah {y_future[0]:.2f}.
        Berikan 1-2 poin rekomendasi singkat berdasarkan tren ini.
        """
        recommendation = get_groq_prescription(prompt, "Rekomendasi singkat")

        # 5. Kembalikan data
        return {
            'historical_labels': X_train[time_col].tolist(),
            'historical_data': y_train.tolist(),
            'future_labels': X_future.flatten().tolist(),
            'future_data': y_future.tolist(),
            'model_used': 'Regresi Linear Sederhana',
            'recommendation': recommendation,
            'forecast_html_table': None # Tidak ada tabel pendukung
        }
    except Exception as e:
        return {'error': str(e)}

def get_analysis_recommendation(df):
    """
    Menganalisis DataFrame dan merekomendasikan jenis analisis.
    Mengembalikan daftar string.
    """
    recommendations = []
    
    # Tentukan kolom waktu dan target yang umum
    COMMON_TIME_COLS = ['tahun', 'tanggal', 'date', 'year', 'month']
    COMMON_TARGET_COLS = ['penjualan', 'sales', 'target', 'value', 'jumlah']
    
    df_cols_lower = [col.lower() for col in df.columns]
    
    has_time_col = any(col in df_cols_lower for col in COMMON_TIME_COLS)
    has_target_col = any(col in df_cols_lower for col in COMMON_TARGET_COLS)

    # 1. Aturan PREDIKTIF: (Paling spesifik)
    if has_time_col and has_target_col:
        recommendations.append(
            "**Prediktif**: Dataset Anda memiliki kolom Waktu dan Target. "
            "Anda bisa menjalankan prediksi *time series*."
        )

    # 2. Aturan DIAGNOSTIK: (Cek outlier)
    try:
        df_numeric = df.select_dtypes(include=np.number)
        if not df_numeric.empty:
            # Ambil kolom numerik pertama untuk dicek
            col_to_check = df_numeric.columns[0] 
            q1 = df_numeric[col_to_check].quantile(0.25)
            q3 = df_numeric[col_to_check].quantile(0.75)
            iqr = q3 - q1
            lower_bound = q1 - 1.5 * iqr
            upper_bound = q3 + 1.5 * iqr
            
            outliers = df_numeric[
                (df_numeric[col_to_check] < lower_bound) | 
                (df_numeric[col_to_check] > upper_bound)
            ]
            
            if not outliers.empty:
                recommendations.append(
                    "**Diagnostik**: Terdeteksi adanya *outlier* (data anomali) "
                    f"di kolom '{col_to_check}'. Coba periksa di tab EDA."
                )
    except Exception as e:
        print(f"Gagal cek outlier untuk diagnostik: {e}")

    # 3. Aturan DESKRIPTIF: (Default)
    if not has_target_col:
        recommendations.append(
            "**Deskriptif**: Ini adalah dataset yang bagus untuk analisis deskriptif. "
            "Tab 'Deskriptif' dan 'EDA' akan sangat membantu."
        )

    # 4. Aturan PRESKRIPTIF: (Selalu tersedia)
    recommendations.append(
        "**Preskriptif**: Setelah Anda memahami data (via Deskriptif/EDA), "
        "gunakan tab 'Preskriptif' untuk mendapatkan rekomendasi kebijakan dari AI."
    )
    
    return recommendations

def run_multivariate_regression_for_chart(df_main, df_other, join_col, target_col, other_vars_cols):
    """
    Menggabungkan dua DataFrame, melatih Regresi, memprediksi,
    dan mendapatkan rekomendasi Groq.
    """
    try:
        # 1. Siapkan kolom
        other_vars_list = [col.strip() for col in other_vars_cols.split(',')]
        
        # 2. Gabungkan (Merge) dua dataset
        df = pd.merge(
            df_main[[join_col, target_col]],
            df_other[[join_col] + other_vars_list],
            on=join_col,
            how='outer' # 'outer' untuk menyimpan baris masa depan dari df_other
        )

        # 3. Pisahkan data historis (untuk train) dan data masa depan (untuk predict)
        df_train = df[df[target_col].notna()]
        df_future = df[df[target_col].isna()]
        
        if df_train.empty:
            return {'error': 'Data historis tidak ditemukan setelah digabung.'}
        if df_future.empty:
            return {'error': 'Data masa depan tidak ditemukan di file Variabel Lain. Pastikan Anda menyertakan baris untuk tahun/periode masa depan.'}

        # 4. Latih Model (Regresi Linear Berganda)
        features = [join_col] + other_vars_list # Fitur X
        X_train = df_train[features]
        y_train = df_train[target_col]
        
        model = LinearRegression()
        model.fit(X_train, y_train)

        # 5. Prediksi Masa Depan
        X_future = df_future[features]
        y_future = model.predict(X_future)
        
        # 6. Dapatkan Rekomendasi Groq
        prompt = f"""
        Berdasarkan data historis (contoh: {df_train.tail(2).to_string()}) 
        dan hasil prediksi beberapa periode ke depan:
        ---
        {pd.DataFrame(y_future, columns=['Prediksi'], index=X_future[join_col]).to_string()}
        ---
        Berikan 3-5 poin rekomendasi kebijakan atau langkah aksi yang harus dilakukan 
        berdasarkan tren prediksi ini.
        """
        recommendation = get_groq_prescription(prompt, "Rekomendasi kebijakan")

        # 7. Kembalikan semua data
        return {
            'historical_labels': df_train[join_col].tolist(),
            'historical_data': y_train.tolist(),
            'future_labels': df_future[join_col].tolist(),
            'future_data': y_future.tolist(),
            'model_used': 'Regresi Linear Multivariat',
            'recommendation': recommendation
        }

    except Exception as e:
        print(f"Error Regresi Multivariat: {e}")
        return {'error': str(e)}
    
def run_var_forecasting(df, time_col, target_col, other_vars_list, periods_to_predict):
    """
    Menjalankan model Vector AutoRegression (VAR) untuk memprediksi
    semua variabel secara bersamaan.
    """
    try:
        # 1. Siapkan data
        all_cols = [target_col] + other_vars_list

        # Buat DataFrame baru hanya dengan kolom yang relevan
        # Coba konversi paksa semua ke numerik, abaikan yang gagal
        df_var = df[[time_col] + all_cols].copy()

        # Coba konversi semua kolom kecuali 'time_col'
        for col in all_cols:
             df_var[col] = pd.to_numeric(df_var[col], errors='coerce')

        df_var = df_var.set_index(time_col) # Set 'Tahun' sebagai index
        df_var = df_var.dropna() # Hapus baris dengan data non-numerik (penting!)

        if df_var.shape[1] != len(all_cols):
            return {'error': 'Beberapa kolom gagal dikonversi ke numerik.'}
        if df_var.empty or len(df_var) < 5: # VAR butuh beberapa data
            return {'error': 'Data tidak cukup untuk VAR setelah dibersihkan. Periksa tipe data Anda.'}

        # 2. Latih Model VAR
        model = VAR(df_var)
        # 'maxlags' bisa diotomatisasi, tapi 2 adalah default yang aman untuk data tahunan kecil
        results = model.fit(maxlags=2) 

        # 3. Prediksi Masa Depan
        lag_order = results.k_ar
        forecast_input = df_var.values[-lag_order:]

        forecast = results.forecast(y=forecast_input, steps=periods_to_predict)

        # 4. Format Hasil Prediksi
        last_year = int(df_var.index.max())
        future_index = pd.RangeIndex(
            start=last_year + 1, 
            stop=last_year + 1 + periods_to_predict
        )
        forecast_df = pd.DataFrame(forecast, columns=df_var.columns, index=future_index)
        forecast_df.index.name = time_col

        # 5. Dapatkan Rekomendasi Groq
        prompt = f"""
        Saya telah menjalankan model prediksi time series multivariat (VAR).
        Data historis saya (3 tahun terakhir):
        {df_var.tail(3).to_string()}

        Hasil prediksi otomatis untuk {periods_to_predict} tahun ke depan adalah:
        {forecast_df.to_string()}

        Tolong analisis pola ini. Fokus pada kolom target utama '{target_col}'.
        Berikan 3-5 poin rekomendasi kebijakan atau langkah aksi yang harus dilakukan
        berdasarkan tren gabungan ini.
        """
        recommendation = get_groq_prescription(prompt, "Rekomendasi kebijakan")

        # 6. Kembalikan semua data
        return {
            'historical_df': df_var.to_dict('list'),
            'historical_labels': df_var.index.tolist(),
            'forecast_df': forecast_df.reset_index().to_dict('list'), # Kirim sebagai dict
            'forecast_html_table': forecast_df.to_html(
                classes='table table-sm table-striped table-hover text-center align-middle', 
                justify='center'
            ),
            'target_col': target_col,
            'model_used': f'VAR (Lags={lag_order})',
            'recommendation': recommendation
        }

    except Exception as e:
        print(f"Error VAR Forecasting: {e}")
        return {'error': str(e)}

def generate_timeseries_analysis(df):
    """
    Memproses data untuk Time Series (Optimized & Simplified).
    """
    print("--- Menjalankan Analisis Time Series... ---")
    try:
        # 1. Deteksi Kolom (Sama seperti sebelumnya)
        cols_lower = [c.lower() for c in df.columns]
        time_col = next((col for col in df.columns if col.lower() in ['tahun', 'year', 'date', 'tanggal', 'bulan']), None)
        
        numeric_cols = df.select_dtypes(include=np.number).columns.tolist()
        potential_targets = [c for c in numeric_cols if c != time_col]
        
        target_col = next((c for c in potential_targets if c.lower() in ['penjualan', 'sales', 'amount', 'total']), None)
        if not target_col and potential_targets:
            target_col = potential_targets[-1]

        if not time_col or not target_col:
            return {'error': 'Kolom Waktu/Target tidak ditemukan.'}

        # 2. Persiapkan Data (Sama seperti sebelumnya)
        df_ts = df[[time_col, target_col]].copy()
        
        try:
            if pd.api.types.is_numeric_dtype(df_ts[time_col]):
                df_ts['date_index'] = pd.to_datetime(df_ts[time_col], format='%Y', errors='coerce')
                period = 1
            else:
                df_ts['date_index'] = pd.to_datetime(df_ts[time_col], errors='coerce')
                period = 12
        except:
            return {'error': 'Gagal format tanggal.'}

        df_ts = df_ts.dropna(subset=['date_index', target_col])
        df_ts = df_ts.sort_values(by='date_index')
        df_ts = df_ts.set_index('date_index')

        if len(df_ts) < 5: 
            chart_data = {
                'labels': df[time_col].tolist(),
                'values': df[target_col].tolist(),
                'label_name': time_col,
                'value_name': target_col
            }
            return {'chart_data': chart_data, 'decomposition_plot': None}

        # 3. Plot Dekomposisi (Disederhanakan & Dioptimalkan)
        decomposition_plot = None
        try:
            safe_period = period if len(df_ts) >= period * 2 else 2
            
            result = seasonal_decompose(df_ts[target_col], model='additive', period=safe_period)
            
            # --- OPTIMASI DI SINI ---
            # Gunakan Figure object dengan ukuran lebih kecil
            fig = Figure(figsize=(8, 6)) # Ukuran diperkecil dari 10x8
            axes = fig.subplots(4, 1, sharex=True)
            
            # Plot manual yang ringan
            axes[0].plot(result.observed, color='k', linewidth=1) # Garis lebih tipis
            axes[0].set_ylabel('Data', fontsize=8)
            axes[0].set_title(f'Dekomposisi: {target_col}', fontsize=10)
            
            axes[1].plot(result.trend, color='b', linewidth=1)
            axes[1].set_ylabel('Tren', fontsize=8)
            
            axes[2].plot(result.seasonal, color='g', linewidth=1)
            axes[2].set_ylabel('Musiman', fontsize=8)
            
            axes[3].plot(result.resid, color='r', linestyle='None', marker='.', markersize=2)
            axes[3].set_ylabel('Residu', fontsize=8)
            
            # Kurangi padding agar proses layout lebih cepat
            fig.subplots_adjust(hspace=0.5) 
            
            # Konversi ke base64 (menggunakan helper yang sudah ada)
            decomposition_plot = _plot_to_base64(fig)
            
        except Exception as e:
            print(f"Gagal dekomposisi (Lanjut): {e}")
            # Jangan return error, cukup skip plotnya

        # 4. Siapkan Data JSON
        chart_data = {
            'labels': df_ts.index.astype(str).tolist(),
            'values': df_ts[target_col].tolist(),
            'label_name': time_col,
            'value_name': target_col
        }

        return {
            'chart_data': chart_data,
            'decomposition_plot': decomposition_plot
        }

    except Exception as e:
        print(f"Error TS: {e}")
        return {'error': str(e)}
    
# --- (5) CLUSTERING (BARU) ---

def generate_clustering_analysis(df, n_clusters=3):
    """
    Melakukan K-Means Clustering otomatis.
    Output: Plot Elbow, Plot Scatter 2D (PCA), dan Analisis AI.
    """
    print("--- Menjalankan Clustering... ---")
    try:
        # 1. Persiapan Data
        # Hanya ambil numerik dan hapus baris kosong
        df_numeric = df.select_dtypes(include=np.number).dropna()
        
        # Hapus kolom ID atau Tahun jika dianggap mengganggu (opsional, tapi disarankan)
        cols_to_drop = [c for c in df_numeric.columns if c.lower() in ['id', 'no', 'tahun', 'year']]
        df_clean = df_numeric.drop(columns=cols_to_drop, errors='ignore')

        if df_clean.shape[1] < 2:
            return {'error': 'Data tidak cukup (butuh minimal 2 kolom variabel numerik).'}
        if len(df_clean) < 10:
            return {'error': 'Data terlalu sedikit untuk clustering.'}

        # Sampling jika data terlalu besar (biar cepat)
        if len(df_clean) > 1000:
            df_clean = df_clean.sample(n=1000, random_state=42)

        # 2. Standard Scaling (Penting untuk K-Means)
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(df_clean)

        # --- BAGIAN A: ELBOW METHOD (Mencari K optimal) ---
        inertias = []
        k_range = range(1, min(11, len(df_clean)))
        for k in k_range:
            km = KMeans(n_clusters=k, random_state=42, n_init=10)
            km.fit(X_scaled)
            inertias.append(km.inertia_)
        
        # Plot Elbow
        fig_elbow = Figure(figsize=(6, 4))
        ax = fig_elbow.subplots()
        ax.plot(k_range, inertias, 'bx-')
        ax.set_xlabel('Jumlah Cluster (k)')
        ax.set_ylabel('Inertia')
        ax.set_title('Metode Elbow (Cari Tekukan)')
        ax.grid(True, linestyle='--', alpha=0.6)
        elbow_plot = _plot_to_base64(fig_elbow)

        # --- BAGIAN B: K-MEANS CLUSTERING (Default k=3) ---
        kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        clusters = kmeans.fit_predict(X_scaled)
        
        # Tambahkan label ke data asli untuk analisis
        df_clean['Cluster'] = clusters

        # --- BAGIAN C: VISUALISASI PCA (2D) ---
        # Kita ubah data banyak dimensi menjadi 2 dimensi (PC1, PC2) agar bisa digambar
        pca = PCA(n_components=2)
        principal_components = pca.fit_transform(X_scaled)
        
        fig_scatter = Figure(figsize=(8, 6))
        ax2 = fig_scatter.subplots()
        
        scatter = ax2.scatter(
            principal_components[:, 0], 
            principal_components[:, 1], 
            c=clusters, 
            cmap='viridis', 
            alpha=0.7,
            edgecolor='k'
        )
        ax2.set_xlabel('Principal Component 1')
        ax2.set_ylabel('Principal Component 2')
        ax2.set_title(f'Visualisasi Cluster (K={n_clusters})')
        
        # Legend manual
        handles, _ = scatter.legend_elements(prop="colors")
        legend_labels = [f"Cluster {i}" for i in range(n_clusters)]
        ax2.legend(handles, legend_labels, title="Groups")
        
        scatter_plot = _plot_to_base64(fig_scatter)

        # --- BAGIAN D: ANALISIS AI (DESKRIPSI CLUSTER) ---
        # Hitung rata-rata tiap cluster untuk dikirim ke AI
        cluster_summary = df_clean.groupby('Cluster').mean().to_string()
        
        ai_prompt = f"""
        Saya telah melakukan K-Means Clustering pada data ini. 
        Berikut adalah rata-rata fitur untuk setiap Cluster:
        {cluster_summary}
        
        Tolong jelaskan karakteristik/profil dari setiap Cluster (0, 1, 2) dengan bahasa bisnis yang mudah dimengerti.
        Berikan nama julukan untuk setiap cluster (contoh: "Cluster Kinerja Tinggi").
        """
        ai_analysis = get_groq_prescription(ai_prompt, "Interpretasi Clustering")

        return {
            'elbow_plot': elbow_plot,
            'scatter_plot': scatter_plot,
            'ai_analysis': ai_analysis
        }

    except Exception as e:
        print(f"Error Clustering: {e}")
        return {'error': str(e)}

