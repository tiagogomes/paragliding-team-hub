from pathlib import Path
import sys
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from app.store import Store

store = Store(root / 'tmp' / 'browser-qa' / 'test.sqlite3')
if not store.state()['people']:
    store.save_person({'name': 'Piloto Fictício QA', 'birth_date': '1990-05-20',
        'address': 'Rua de Teste, 1', 'postal_code': '4700-001', 'city': 'Braga',
        'nationality': 'Portuguesa', 'sex': 'Masculino', 'document_type': 'Cartão Cidadão',
        'document_number': '00000000', 'nif': '000000000', 'license_number': 'PRT 12345',
        'email': 'teste@example.invalid', 'mobile': '900000000'})
print('Synthetic browser QA database ready.')
