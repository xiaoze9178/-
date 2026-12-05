"""Compile reviewed MySQL DDL without connecting to or changing any database."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sqlalchemy.dialects import mysql
from sqlalchemy.schema import CreateIndex, CreateTable
from shop.models import Base

out = Path(__file__).resolve().parent.parent / 'docs' / 'mysql-schema.sql'
out.parent.mkdir(exist_ok=True)
chunks = ['-- Generated from shop/models.py. Create and select your own utf8mb4 database first.',
          '-- This script creates tables only; it does not drop or clear any data.']
for table in Base.metadata.sorted_tables:
    chunks.append(str(CreateTable(table).compile(dialect=mysql.dialect())) + ';')
    for index in table.indexes:
        chunks.append(str(CreateIndex(index).compile(dialect=mysql.dialect())) + ';')
out.write_text('\n\n'.join(chunks) + '\n', encoding='utf-8')
print('Exported docs/mysql-schema.sql')
