from flask import Blueprint, render_template, request, flash, redirect, url_for
# --- INI ADALAH PERUBAHANNYA ---
from app.decorators import admin_required 
# -----------------------------
from app.models import User, Role
from app.forms import AddRoleForm, AssignRoleForm
from app.extensions import db

superuser_bp = Blueprint('superuser', __name__)

# --- DAN DI SINI ---
@superuser_bp.route('/manage_users', methods=['GET', 'POST'])
@admin_required 
def manage_users():
# -----------------
    form = AssignRoleForm()
    # Isi pilihan form dengan user dan role yang ada
    form.user.choices = [(u.id, u.email) for u in User.query.all()]
    form.role.choices = [(r.id, r.name) for r in Role.query.all()]

    if form.validate_on_submit():
        user = User.query.get(form.user.data)
        role = Role.query.get(form.role.data)
        if user and role:
            # Perbarui untuk menangani relasi many-to-many
            if role not in user.roles:
                user.roles.append(role)
                db.session.commit()
                flash(f'Role {role.name} berhasil ditambahkan ke {user.email}.', 'success')
            else:
                flash(f'User {user.email} sudah memiliki role {role.name}.', 'info')
        else:
            flash('User atau Role tidak ditemukan.', 'danger')
        return redirect(url_for('superuser.manage_users'))

    users = User.query.all()
    return render_template('superuser/manage_users.html', users=users, form=form)

# --- DAN DI SINI ---
@superuser_bp.route('/manage_roles', methods=['GET', 'POST'])
@admin_required
def manage_roles():
# -----------------
    form = AddRoleForm()
    if form.validate_on_submit():
        new_role = Role(name=form.name.data)
        db.session.add(new_role)
        db.session.commit()
        flash('Role baru berhasil ditambahkan.', 'success')
        return redirect(url_for('superuser.manage_roles'))
        
    roles = Role.query.all()
    return render_template('superuser/manage_roles.html', roles=roles, form=form)

# --- DAN DI SINI ---
@superuser_bp.route('/roles/delete/<int:id>', methods=['POST'])
@admin_required
def delete_role(id):
# -----------------
    role = Role.query.get_or_404(id)
    # Tambahkan logika untuk mencegah penghapusan role dasar
    if role.name in ('OPD', 'Admin', 'Pimpinan'): # Sesuaikan dengan role baru Anda
        flash(f'Role dasar {role.name} tidak dapat dihapus.', 'danger')
        return redirect(url_for('superuser.manage_roles'))
        
    if role.users: # Cek apakah ada user yang masih menggunakan role ini
        flash('Tidak dapat menghapus role yang masih digunakan oleh user.', 'danger')
        return redirect(url_for('superuser.manage_roles'))

    db.session.delete(role)
    db.session.commit()
    flash('Role berhasil dihapus.', 'success')
    return redirect(url_for('superuser.manage_roles'))

# Anda mungkin perlu halaman untuk menghapus role dari user
@superuser_bp.route('/user/<int:user_id>/remove_role/<int:role_id>', methods=['POST'])
@admin_required
def remove_role_from_user(user_id, role_id):
    user = User.query.get_or_404(user_id)
    role = Role.query.get_or_404(role_id)
    
    if role in user.roles:
        user.roles.remove(role)
        db.session.commit()
        flash(f'Role {role.name} telah dihapus dari {user.email}.', 'success')
    else:
        flash(f'User {user.email} tidak memiliki role {role.name}.', 'info')
        
    return redirect(url_for('superuser.manage_users'))