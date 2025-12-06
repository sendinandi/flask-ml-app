from app import create_app, db
# 1. Import model Tab
from app.models import User, Role, Tab 

app = create_app()

# Perintah ini memungkinkan Anda membuat role dan super user pertama kali
# Jalankan di terminal: flask create-init-data
# (Pastikan User, Role, Tab, AuditLog sudah di-import dari app.models)

@app.cli.command("create-init-data")
def create_init_data():
    """Membuat role awal, tabs sistem, dan admin utama."""
    db.create_all()
    
    # === 1. Buat Roles ===
    print("Memeriksa roles...")
    # Ganti nama roles sesuai permintaan Anda
    roles_to_create = ['OPD', 'Admin', 'Pimpinan'] 
    role_objects = {}
    for role_name in roles_to_create:
        role = Role.query.filter_by(name=role_name).first()
        if not role:
            role = Role(name=role_name)
            db.session.add(role)
            print(f"Role '{role_name}' dibuat.")
        role_objects[role_name] = role
    
    db.session.commit()
    print("Roles selesai diproses.")

    # === 2. Buat Admin Utama (SuperUser) ===
    print("Memeriksa Admin Utama...")
    admin_user = User.query.filter_by(email='admin@example.com').first()
    
    if not admin_user:
        admin_user = User(
            name='Admin Utama',
            email='admin@example.com'
        )
        admin_user.set_password('adminpassword123') # Ganti password ini
        
        # --- LOGIKA BARU UNTUK MENETAPKAN ROLE ---
        # Beri dia role 'Admin' dan 'Pimpinan'
        admin_user.roles.append(role_objects['Admin'])
        admin_user.roles.append(role_objects['Pimpinan'])
        # ------------------------------------
        
        db.session.add(admin_user)
        db.session.commit()
        print("User 'admin@example.com' (pass: 'adminpassword123') dibuat dengan role 'Admin' dan 'Pimpinan'.")
    else:
        print("Admin Utama sudah ada.")
        
    # === 3. Buat Tabs Sistem ===
    print("Memeriksa tabs sistem...")
    tabs_to_create = ['Predictive', 'Diagnostic', 'Prescriptive', 'Descriptive', 'EDA']
    
    for tab_name in tabs_to_create:
        tab = Tab.query.filter_by(name=tab_name).first()
        if not tab:
            new_tab = Tab(
                name=tab_name,
                user_id=admin_user.id  # Tetapkan Admin sebagai pembuat
            )
            db.session.add(new_tab)
            print(f"Tab sistem '{tab_name}' dibuat.")
            
    db.session.commit()
    print("Tabs sistem selesai diproses.")


if __name__ == '__main__':
    app.run(debug=True)