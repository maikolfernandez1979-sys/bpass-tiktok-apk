from app import app

try:
    from test_bucle_render import bp_prueba_bucle
    if 'app' in globals() and 'bp_prueba_bucle' not in app.blueprints:
        app.register_blueprint(bp_prueba_bucle)
except Exception as _err_bucle:
    print(f'[AVISO] No se registro bp_prueba_bucle: {_err_bucle}')