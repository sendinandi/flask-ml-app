from functools import wraps
from flask_login import current_user
from flask import abort

def admin_required(f):
    """
    Decorator: Memeriksa apakah user punya role 'Admin' ATAU 'Pimpinan'.
    Ini memungkinkan Pimpinan mengakses menu Data Master (Upload, Dataset, Tabs).
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return abort(403) # Forbidden
        
        # --- MODIFIKASI DI SINI ---
        # Cek apakah user adalah Admin ATAU Pimpinan
        if not (current_user.has_role('Admin') or current_user.has_role('Pimpinan')):
            return abort(403) # Tolak jika bukan salah satu dari keduanya
        # --------------------------
            
        return f(*args, **kwargs)
    return decorated_function

def pimpinan_required(f):
    """
    Decorator khusus untuk halaman Pimpinan.
    (Admin juga diizinkan masuk sebagai superuser).
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return abort(403)
        
        # Cek Pimpinan ATAU Admin
        if not (current_user.has_role('Pimpinan') or current_user.has_role('Admin')):
            return abort(403)
            
        return f(*args, **kwargs)
    return decorated_function