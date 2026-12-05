"""Interactive first-admin creation for an empty SEED_DEMO=0 database."""
import getpass
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sqlalchemy import select
from werkzeug.security import generate_password_hash
from run import app
from shop.models import User

email = input('Admin email: ').strip().lower()
name = input('Display name: ').strip()
password = getpass.getpass('Password (8+ chars, letters and digits): ')
confirmation = getpass.getpass('Confirm password: ')
if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email) or len(email)>190 or not 2<=len(name)<=40:
    raise SystemExit('Invalid email or display name.')
if password != confirmation or not 8<=len(password)<=128 or not re.search('[A-Za-z]',password) or not re.search(r'\d',password):
    raise SystemExit('Invalid password or confirmation mismatch.')
with app.extensions['db_factory']() as db:
    if db.scalar(select(User).where(User.email == email)):
        raise SystemExit('Account already exists. Existing accounts are not changed.')
    db.add(User(email=email,name=name,role='admin',password_hash=generate_password_hash(password)))
    db.commit()
print('Admin account created.')
