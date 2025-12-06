from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, current_user, login_required
from app.models import User, Role
from app.extensions import db
from app.forms import LoginForm, RegistrationForm

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.welcome'))
    
    form = RegistrationForm()
    if form.validate_on_submit():
        
        # --- LOGIKA BARU DI SINI ---
        # 1. Cari role default 'OPD'
        default_role = Role.query.filter_by(name='OPD').first()
        if not default_role:
            # Ini adalah error fatal jika 'OPD' tidak ada di database
            # Jalankan 'flask create-init-data' untuk memperbaikinya
            flash('Sistem error: Role "OPD" tidak ditemukan. Hubungi administrator.', 'danger')
            return redirect(url_for('auth.register'))
            
        # 2. Buat user baru
        user = User(
            name=form.name.data,
            email=form.email.data
        )
        user.set_password(form.password.data)
        
        # 3. Tambahkan role 'OPD' ke user (logika Many-to-Many)
        user.roles.append(default_role)
        # --- AKHIR LOGIKA BARU ---
        
        db.session.add(user)
        db.session.commit()
        
        flash('Registrasi berhasil! Silakan login.', 'success')
        return redirect(url_for('auth.login'))
    
    return render_template('auth/register.html', title='Register', form=form)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
        
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user is None or not user.check_password(form.password.data):
            flash('Email atau password salah.', 'danger')
            return redirect(url_for('auth.login'))
        
        login_user(user, remember=form.remember_me.data)
        flash('Login berhasil.', 'success')
        # Redirect ke halaman yang diinginkan sebelumnya, atau ke dashboard
        next_page = request.args.get('next')
        return redirect(next_page) if next_page else redirect(url_for('main.welcome'))
        
    return render_template('auth/login.html', title='Login', form=form)

@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Anda telah logout.', 'info')
    return redirect(url_for('auth.login'))