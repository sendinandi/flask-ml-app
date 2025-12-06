from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, BooleanField, SubmitField, TextAreaField, SelectField, IntegerField, SelectMultipleField
from wtforms.validators import DataRequired, Email, EqualTo, ValidationError, Optional
from flask_wtf.file import FileField, FileAllowed
from app.models import User

class LoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    remember_me = BooleanField('Ingat Saya')
    submit = SubmitField('Login')

class RegistrationForm(FlaskForm):
    name = StringField('Nama', validators=[DataRequired()])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    confirm_password = PasswordField('Konfirmasi Password', 
                                     validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Daftar')

    def validate_email(self, email):
        user = User.query.filter_by(email=email.data).first()
        if user:
            raise ValidationError('Email sudah terdaftar. Silakan gunakan email lain.')

class UploadDatasetForm(FlaskForm):
    name = StringField('Nama Dataset', validators=[DataRequired()])
    description = TextAreaField('Deskripsi')
    file = FileField('File Dataset (HANYA .csv)', validators=[
        DataRequired(), 
        FileAllowed(['csv'], 'Hanya file .csv yang diizinkan!')
    ])

    permission_level = SelectField(
        'Tingkat Izin (Permission)',
        choices=[
            ('publik', 'Publik (Bisa dilihat semua orang)'),
            ('terbatas', 'Terbatas (Hanya OPD dan Pimpinan)'),
            ('rahasia', 'Rahasia (Hanya Pimpinan dan Admin)')
        ],
        validators=[DataRequired()],
        default='publik'
    )
    # AKHIR PERUBAHAN
    is_multi_year = BooleanField('Lebih dari 1 tahun?')
    year_start = IntegerField('Tahun Mulai', validators=[Optional()])
    year_end = IntegerField('Tahun Selesai', validators=[Optional()])
    submit = SubmitField('Next') # Teks ini akan kita ganti di template
    
class AddTabForm(FlaskForm):
    name = StringField('Nama Tab', validators=[DataRequired()])
    submit = SubmitField('Tambah Tab')

class AddRoleForm(FlaskForm):
    name = StringField('Nama Role', validators=[DataRequired()])
    submit = SubmitField('Tambah Role')

class AssignRoleForm(FlaskForm):
    user = SelectField('Pilih User', coerce=int, validators=[DataRequired()])
    role = SelectField('Pilih Role', coerce=int, validators=[DataRequired()])
    submit = SubmitField('Tetapkan Role')

class EditDatasetForm(FlaskForm):
    name = StringField('Nama Dataset', validators=[DataRequired()])
    description = TextAreaField('Deskripsi')
    is_multi_year = BooleanField('Lebih dari 1 tahun?')
    year_start = IntegerField('Tahun Mulai', validators=[Optional()])
    year_end = IntegerField('Tahun Selesai', validators=[Optional()])
    submit = SubmitField('Simpan Perubahan')