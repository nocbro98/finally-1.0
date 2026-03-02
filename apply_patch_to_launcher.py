# apply_patch_to_launcher.py
# Agrega "import algo_patch" al inicio de run_integrated_bot.py (solo si no existe ya)

import os

LAUNCHER_FILE = "run_integrated_bot.py"

if not os.path.exists(LAUNCHER_FILE):
    print(f"Error: No se encontró {LAUNCHER_FILE} en el directorio actual.")
    exit(1)

with open(LAUNCHER_FILE, 'r', encoding='utf-8') as f:
    content = f.read()

if 'import algo_patch' not in content:
    # Insertamos al inicio, después de posibles shebangs o encoding comments
    lines = content.splitlines()
    insert_pos = 0
    for i, line in enumerate(lines):
        if line.strip() and not line.strip().startswith('#'):
            insert_pos = i
            break
    
    new_lines = lines[:insert_pos] + ['import algo_patch', ''] + lines[insert_pos:]
    new_content = '\n'.join(new_lines)
    
    with open(LAUNCHER_FILE, 'w', encoding='utf-8') as f:
        f.write(new_content)
    
    print(f"Éxito: 'import algo_patch' agregado al inicio de {LAUNCHER_FILE}")
else:
    print(f"'import algo_patch' ya existe en {LAUNCHER_FILE} → no se modificó")