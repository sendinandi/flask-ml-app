from .extensions import db
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

# --- TABEL ASOSIASI (BARU) ---

# Tabel asosiasi untuk User <-> Role (Many-to-Many)
user_roles_table = db.Table('user_roles',
    db.Column('user_id', db.Integer, db.ForeignKey('users.id'), primary_key=True),
    db.Column('role_id', db.Integer, db.ForeignKey('roles.id'), primary_key=True)
)

# Tabel Asosiasi Many-to-Many (Ini sudah ada sebelumnya)
tab_datasets = db.Table('tab_datasets',
    db.Column('tab_id', db.Integer, db.ForeignKey('tabs.id'), primary_key=True),
    db.Column('ds_id', db.Integer, db.ForeignKey('datasets.id'), primary_key=True),
    db.Column('created_at', db.TIMESTAMP, default=datetime.utcnow)
)

# --- MODEL UTAMA ---

class Role(db.Model):
    __tablename__ = 'roles'
    id = db.Column(db.Integer, primary_key=True)
    # Ganti nama 'User', 'Admin', 'SuperUser' dengan 'OPD', 'Admin', 'Pimpinan'
    name = db.Column(db.String(50), unique=True, nullable=False) 
    # 'users' backref akan dibuat oleh relasi User

    def __repr__(self):
        return f'<Role {self.name}>'

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    
    # --- PERUBAHAN BESAR DI SINI ---
    # Hapus 'role_id = db.Column(db.ForeignKey('roles.id'))'
    # Ganti dengan relasi Many-to-Many
    roles = db.relationship('Role', secondary=user_roles_table, lazy='subquery',
                            backref=db.backref('users', lazy=True))
    # --- AKHIR PERUBAHAN ---

    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.TIMESTAMP, default=datetime.utcnow)
    updated_at = db.Column(db.TIMESTAMP, default=datetime.utcnow, onupdate=datetime.utcnow)

    uploaded_datasets = db.relationship('Dataset', backref='uploader', lazy=True)
    tabs_created = db.relationship('Tab', backref='creator', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    # --- FUNGSI HELPER BARU ---
    def has_role(self, role_name):
        """Cek apakah user memiliki role tertentu."""
        for role in self.roles:
            if role.name == role_name:
                return True
        return False
    # --- AKHIR FUNGSI HELPER ---

    def __repr__(self):
        return f'<User {self.email}>'

class Dataset(db.Model):
    __tablename__ = 'datasets'
    id = db.Column(db.Integer, primary_key=True)
    uploaded_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    file_path = db.Column(db.String(255), nullable=False)
    is_multi_year = db.Column(db.Boolean, default=False)
    year_start = db.Column(db.Integer)
    year_end = db.Column(db.Integer)
    created_at = db.Column(db.TIMESTAMP, default=datetime.utcnow)
    updated_at = db.Column(db.TIMESTAMP, default=datetime.utcnow, onupdate=datetime.utcnow)

    # --- TAMBAHAN UNTUK PERMISSION ---
    # Kita gunakan Enum untuk tipe permission
    permission_level = db.Column(db.Enum('publik', 'terbatas', 'rahasia', name='permission_enum'), 
                                 nullable=False, 
                                 default='publik')
    # --- AKHIR TAMBAHAN ---
    
    tabs = db.relationship('Tab', secondary=tab_datasets, lazy='subquery',
                           backref=db.backref('datasets', lazy=True))

class Tab(db.Model):
    # ... (Tidak ada perubahan di model Tab) ...
    __tablename__ = 'tabs'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    created_at = db.Column(db.TIMESTAMP, default=datetime.utcnow)
    updated_at = db.Column(db.TIMESTAMP, default=datetime.utcnow, onupdate=datetime.utcnow)

class AuditLog(db.Model):
    # ... (Tidak ada perubahan di model AuditLog) ...
    __tablename__ = 'audit_logs'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    action = db.Column(db.String(100), nullable=False)
    details = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.TIMESTAMP, default=datetime.utcnow)
    user = db.relationship('User', backref='audit_logs')

# --- MODEL BARU UNTUK LOG ANALISIS ---
class AnalysisLog(db.Model):
    __tablename__ = 'analysis_logs'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    dataset_id = db.Column(db.Integer, db.ForeignKey('datasets.id'), nullable=True)
    analysis_type = db.Column(db.String(100), nullable=False) # Cth: 'PREDICTIVE', 'DIAGNOSTIC'
    
    # Kita gunakan JSON untuk menyimpan parameter unik setiap analisis
    parameters = db.Column(db.JSON, nullable=True) 
    created_at = db.Column(db.TIMESTAMP, default=datetime.utcnow)

    # Relasi
    user = db.relationship('User', backref='analysis_logs')
    dataset = db.relationship('Dataset', backref='analysis_logs')

    def __repr__(self):
        return f'<AnalysisLog {self.analysis_type} by User {self.user_id}>'