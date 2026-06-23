# 1. Todo lo relacionado con Flask y Flask-Login en un solo lugar
from flask import Flask, render_template, redirect, url_for, request, flash, jsonify
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user

# 2. Seguridad y Encriptación (Herramientas de contraseñas y Fernet juntas)
from werkzeug.security import generate_password_hash, check_password_hash
from cryptography.fernet import Fernet

# 3. Conectividad, Redes y APIs Externas
import psycopg2
from netmiko import ConnectHandler
import requests

# 4. Utilidades del Sistema y Manejo de Fechas/Variables
import os
import json
from datetime import datetime
from dotenv import load_dotenv


from flask import Flask, request, redirect, url_for, flash
# Supongamos que usas Netmiko para conectar con MikroTik o tus OLTs
from netmiko import ConnectHandler
from netmiko.exceptions import NetmikoTimeoutException, NetmikoAuthenticationException

import os

load_dotenv("clave.env")
LLAVE_SECRETA = os.getenv("CLAVE_ENCRIPCION")
if not LLAVE_SECRETA:
    raise ValueError("No se encontró la variable CLAVE_ENCRIPCION en el archivo .env")
cipher_suite = Fernet(LLAVE_SECRETA.encode())

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

app = Flask(__name__,
            template_folder=os.path.join(BASE_DIR, 'frontend', 'templates'),
            static_folder=os.path.join(BASE_DIR, 'frontend', 'static'))


WISPHUB_API_KEY = "kvgI3YjV.COKXJ8WZmY5k1CJwT68PvCWybVjKZV0G"
WISPHUB_URL = "https://sandbox-api.wisphub.net/api/tickets/"
app.secret_key = "hola_soy_un_user562"

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

#BASE DE DATOS
DB_HOST = "postgres_db" #192.168.20.202
DB_NAME = "isp_db"
DB_USER = "jeimi"
DB_PASS = "montiel18"

def get_db_connection():
    return psycopg2.connect(host=DB_HOST, database=DB_NAME, user=DB_USER, password=DB_PASS, port="5432")
def generar_ticket_automatico(id_servicio, tecnico, respuestas_ia, fecha_alerta_str=None):
    if fecha_alerta_str:
        try:
            fecha_limpia = str(fecha_alerta_str)[:19]
            fecha_base = datetime.strptime(fecha_limpia, "%Y-%m-%d %H:%M:%S")
        except Exception:
            fecha_base = datetime.now()
    else:
        fecha_base = datetime.now()
        
    fecha_inicio_dt = datetime(
        year=fecha_base.year, 
        month=fecha_base.month, 
        day=fecha_base.day, 
        hour=9, 
        minute=0, 
        second=0
    )
    fecha_fin_dt = datetime(
        year=fecha_base.year, 
        month=fecha_base.month, 
        day=fecha_base.day, 
        hour=10, 
        minute=0, 
        second=0
    )
    
    fecha_inicio_str = fecha_inicio_dt.strftime("%d/%m/%Y %H:%M:%S")
    fecha_final_str = fecha_fin_dt.strftime("%d/%m/%Y %H:%M:%S")

    descripcion_html = (
        f"<p><strong>Problema:</strong> {respuestas_ia.get('problema', 'Internet Lento')}</p>"
        f"<p><strong>Causa:</strong> {respuestas_ia.get('causa', 'Sin especificar')}</p>"
        f"<p><strong>Solución:</strong> {respuestas_ia.get('solucion', 'Sin especificar')}</p>"
    )

    ticket_payload = {
        "servicio": int(id_servicio),
        "asunto": "Internet Lento",
        "asuntos_default": "Internet Lento",
        "tecnico": int(tecnico),
        "descripcion": descripcion_html,
        "estado": respuestas_ia.get("estado_wisp", 1),       
        "prioridad": respuestas_ia.get("prioridad_wisp", 2), 
        "archivo_ticket": "",
        "fecha_inicio": fecha_inicio_str,
        "fecha_final": fecha_final_str,
        "origen_reporte": "oficina",
        "departamento": "Soporte Técnico",
        "departamentos_default": "Soporte Técnico",
        "email_tecnico": "",
    }
    
    headers = {
        "Authorization": f"Api-Key {WISPHUB_API_KEY}",
        "Content-Type": "application/json"
    }

    try:
        response = requests.post(WISPHUB_URL, headers=headers, json=ticket_payload)
        
        if response.status_code in [200, 201]:
            respuesta_json = response.json()
            id_ticket = respuesta_json.get("id_ticket")
            
            print(f"✅ Ticket creado con éxito en WispHub. ID Asignado: {id_ticket}")
            return id_ticket
        else:
            print(f"❌ Error de WispHub ({response.status_code}): {response.text}")
            return False
            
    except Exception as e:
        print(f"Error de red al conectar con WispHub: {e}")
        return False

class Usuario(UserMixin):
    def __init__(self, id_usuario, username, rol, nombre):
        self.id = id_usuario
        self.username = username
        self.rol = rol
        self.nombre = nombre
@login_manager.user_loader
def load_user(user_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id_usuario, username, rol, nombre_completo FROM usuarios_sistema WHERE id_usuario = %s AND activo = TRUE", (user_id,))
    u = cur.fetchone()
    cur.close()
    conn.close()
    if u:
        return Usuario(u[0], u[1], u[2], u[3])
    return None

@app.route("/admin/usuarios/editar/<int:id_usuario>", methods=["GET", "POST"])
@login_required
def editar_usuario(id_usuario):
    if current_user.rol != "admin":
        if request.method == "GET":
            return jsonify({"error": "Acceso denegado"}), 403
        else:
            flash("Acceso denegado.")
            return redirect(url_for("dashboard_general"))
        
    conn = get_db_connection()
    cur = conn.cursor()

    if request.method == "POST":
        nuevo_nombre = request.form.get("nombre_completo") or request.form.get("nombre")
        nuevo_user = request.form.get("username")
        nuevo_rol = request.form.get("rol")
        nueva_pass = request.form.get("password") 

        try:
            # 💡 Validamos que el administrador realmente haya digitado una nueva contraseña
            if nueva_pass and nueva_pass.strip() != "":
                
                # ⚡ LA CLAVE: Encriptamos la nueva contraseña antes de guardarla en PostgreSQL
                pass_encriptada_editar = generate_password_hash(nueva_pass.strip())
                
                cur.execute("""
                    UPDATE usuarios_sistema
                    SET nombre_completo = %s, username = %s, rol = %s, password_hash = %s 
                    WHERE id_usuario = %s;
                """, (nuevo_nombre, nuevo_user, nuevo_rol, pass_encriptada_editar, id_usuario))
            else:
                # Si el campo vino vacío, ignoramos la contraseña para mantener la anterior intacta
                cur.execute("""
                    UPDATE usuarios_sistema
                    SET nombre_completo = %s, username = %s, rol = %s 
                    WHERE id_usuario = %s;
                """, (nuevo_nombre, nuevo_user, nuevo_rol, id_usuario))
                
            conn.commit()
            flash("Usuario actualizado correctamente.")
        except Exception as e:
            conn.rollback()
            print(f"Error al actualizar usuario: {e}")
            flash(f"Error al actualizar: {e}")
        finally:
            cur.close()
            conn.close()
            
        return redirect(url_for("dashboard_general"))

    # --- FLUJO GET: OBTENER DATOS EN SEGUNDO PLANO (FETCH API) ---
    try:
        # 💡 Cambiado a tu tabla real: 'usuarios'
        cur.execute("SELECT id_usuario, username, nombre_completo, rol FROM usuarios_sistema WHERE id_usuario = %s;", (id_usuario,))
        usuario = cur.fetchone()
    except Exception as e:
        print(f"Error al consultar usuario: {e}")
        usuario = None
    finally:
        cur.close()
        conn.close()

    if not usuario:
        return jsonify({"error": "Usuario no encontrado"}), 404

    # Retornamos los datos con los índices exactos según tu consulta:
    # id_usuario=0, username=1, nombre_completo=2, rol=3
    return jsonify({
        "id_usuario": usuario[0],
        "username": usuario[1],
        "nombre_completo": usuario[2],
        "rol": usuario[3]
    })

@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard_general"))

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT id_usuario, username, password_hash, rol, nombre_completo FROM usuarios_sistema WHERE username = %s AND activo = TRUE", (username,))
        u = cur.fetchone()
        cur.close()
        conn.close()
        
        if u and check_password_hash(u[2], password):
            usuario_obj = Usuario(id_usuario=u[0], username=u[1], rol=u[3], nombre=u[4])
            login_user(usuario_obj)
            return redirect(url_for("dashboard_general"))
        
        flash("Usuario o contraseña incorrectos.")
        return redirect(url_for("login"))
        
    return render_template("login.html")

import requests

@app.route("/dashboard")
@login_required
def dashboard_general():
    conn = get_db_connection()
    
    # 1. Traer OLTS para el selector del HTML (Filtra solo las activas)
    with conn.cursor() as cur_olts:
        cur_olts.execute("SELECT id, nombre FROM olts WHERE estado = TRUE ORDER BY id ASC;")
        lista_olts_selector = cur_olts.fetchall() # ⚡ Renombrado para no confundirse
        
    # =========================================================================
    # 1.B ⚡ USUARIOS PARA EL MODAL DE ADMINISTRACIÓN DE PERSONAL
    # =========================================================================
    with conn.cursor() as cur_usuarios:
        cur_usuarios.execute("""
            SELECT id_usuario, username, password_hash, nombre_completo, rol, activo 
            FROM usuarios_sistema
            ORDER BY id_usuario DESC;
        """)
        lista_usuarios = cur_usuarios.fetchall()

    # =========================================================================
    # 1.C ⚡ NUEVO: TRAER ABSOLUTAMENTE TODAS LAS OLTS PARA EL MODAL DE INFRAESTRUCTURA
    # =========================================================================
    with conn.cursor() as cur_olts_admin:
        cur_olts_admin.execute("""
            SELECT id, nombre, ip_address, usuario, puerto, estado 
            FROM olts 
            ORDER BY id ASC;
        """)
        lista_olts_completa = cur_olts_admin.fetchall() # ⚡ Lista sin filtros para la tabla de control
        
    # 2. Base de datos para alertas
    with conn.cursor() as cur_lectura:
        query_base = """
        SELECT 
            a.id_alerta,
            c.id_cliente,
            c.nombre,
            c.estado,
            c.nombre_router,
            a.tipo_alerta,
            a.cpu_load_actual,
            a.informe_ia,
            a.fecha_alerta,
            a.estado_incidencia,
            a.ticket_enviado,
            a.id_ticket_wisphub,
            o.nombre AS nombre_olt,
            a.id_olt
        FROM alertas_rendimiento a
        JOIN clientes_estados_actual c ON a.id_cliente = c.id_cliente
        LEFT JOIN olts o ON a.id_olt = o.id
        ORDER BY a.fecha_alerta DESC;
    """
        cur_lectura.execute(query_base)
        alertas_cruas = cur_lectura.fetchall()
    
    lista_incidencias = []
    
    wisphub_headers = {
        "Authorization": f"Api-Key {WISPHUB_API_KEY}",
        "Accept": "application/json"
    }

    mapeo_estados_wisphub = {
        1: "Nuevo",
        2: "En progreso",
        3: "Resuelto",
        4: "Cerrado"
    }

    dict_estados_wisphub = {}
    try:
        url_lista_clientes = "https://sandbox-api.wisphub.net/api/clientes/?page_size=500"
        res_lista = requests.get(url_lista_clientes, headers=wisphub_headers, timeout=4)
        
        if res_lista.status_code == 200:
            resultados = res_lista.json().get("results", [])
            for c in resultados:
                id_serv = c.get("id_servicio") or c.get("id")
                if id_serv:
                    dict_estados_wisphub[str(id_serv)] = c.get("estado", "Activo")
    except Exception as e:
        print(f"Error al precargar lista de clientes desde WispHub: {e}")
    
    tickets_cache = {}
    try:
        url_lista_tickets = "https://sandbox-api.wisphub.net/api/tickets/?page_size=500"
        res_tickets = requests.get(url_lista_tickets, headers=wisphub_headers, timeout=4)
        
        if res_tickets.status_code == 200:
            tickets_resultados = res_tickets.json().get("results", [])
            for t in tickets_resultados:
                id_t = t.get("id")
                if id_t:
                    tickets_cache[str(id_t)] = t
    except Exception as e:
        print(f"Error al precargar lista de tickets desde WispHub: {e}")

    # Bucle Principal
    for reg in alertas_cruas:
        id_alerta, id_cliente, nombre, estado_wisphub, router, tipo, cpu, informe_ia, fecha, est_incidencia, ticket_enviado, id_ticket_wisphub, nombre_olt, id_olt = reg
        
        if str(id_cliente) in dict_estados_wisphub:
            estado_wisphub = dict_estados_wisphub[str(id_cliente)]
        
        problema = "Sin detalles"
        causa = "Sin detalles"
        solucion = "Sin detalles"
        datos_ia = {}
        
        if informe_ia:
            try:
                datos_ia = json.loads(informe_ia) if isinstance(informe_ia, str) else informe_ia
                problema = datos_ia.get("explicacion_cambio", "Sin especificar")
                causa = datos_ia.get("causa", "Sin especificar")
                solucion = datos_ia.get("solucion_sugerida", "Sin especificar")
            except Exception:
                problema = str(informe_ia)
        
        prioridad_ia_raw = str(datos_ia.get("prioridad", "2. Normal")).strip()
        mapeo_prioridades = {
            "1. baja": 1, "baja": 1, "1": 1,
            "2. normal": 2, "normal": 2, "2": 2,
            "3. alta": 3, "alta": 3, "3": 3,
            "4. muy alta": 4, "muy alta": 4, "4": 4
        }
        prioridad_final_dashboard = mapeo_prioridades.get(prioridad_ia_raw.lower(), 2)
        estado_dashboard = "Nuevo"
        
        if not ticket_enviado:
            respuestas_ia_mapeadas = {
                "problema": problema,
                "causa": causa,
                "solucion": solucion,
                "estado_wisp": 1, 
                "prioridad_wisp": prioridad_final_dashboard
            }
            id_tecnico_ia = 840011
            
            id_nuevo_ticket = generar_ticket_automatico(
                id_servicio=id_cliente,
                tecnico=id_tecnico_ia,
                respuestas_ia=respuestas_ia_mapeadas,
                fecha_alerta_str=fecha
            )
            
            if id_nuevo_ticket:
                with conn.cursor() as cur_update:
                    cur_update.execute("""
                        UPDATE alertas_rendimiento
                        SET ticket_enviado = TRUE, id_ticket_wisphub = %s
                        WHERE id_alerta = %s;
                    """, (id_nuevo_ticket, id_alerta))
                conn.commit()
                
                id_ticket_wisphub = id_nuevo_ticket
                ticket_enviado = True

        if id_ticket_wisphub:
            if str(id_ticket_wisphub) in tickets_cache:
                ticket_data = tickets_cache[str(id_ticket_wisphub)]
                
                prioridad_wisp = ticket_data.get("prioridad")
                if prioridad_wisp is not None:
                    mapeo_texto_a_num = {
                        "baja": 1, "1": 1,
                        "normal": 2, "2": 2,
                        "alta": 3, "3": 3,
                        "muy alta": 4, "4": 4
                    }
                    if isinstance(prioridad_wisp, dict):
                        id_prio_raw = str(prioridad_wisp.get("id", prioridad_final_dashboard)).strip()
                        nombre_prio_raw = str(prioridad_wisp.get("nombre", "")).lower().strip()
                        prioridad_final_dashboard = mapeo_texto_a_num.get(id_prio_raw, mapeo_texto_a_num.get(nombre_prio_raw, prioridad_final_dashboard))
                    else:
                        prio_str = str(prioridad_wisp).lower().strip()
                        prioridad_final_dashboard = mapeo_texto_a_num.get(prio_str, prioridad_final_dashboard)
                
                estado_wisp_id = ticket_data.get("estado")
                if estado_wisp_id is not None:
                    if isinstance(estado_wisp_id, dict):
                        estado_wisp_id = estado_wisp_id.get("id", 1)
                    
                    try:
                        estado_wisp_id = int(estado_wisp_id)
                    except ValueError:
                        pass

                    if estado_wisp_id in mapeo_estados_wisphub:
                        estado_dashboard = mapeo_estados_wisphub[estado_wisp_id]
                    else:
                        estado_dashboard = str(estado_wisp_id).capitalize()
            else:
                estado_dashboard = "Abierto (WispHub)"
                
        lista_incidencias.append({
            "id_alerta": id_alerta,
            "id_cliente": id_cliente,
            "nombre": nombre,
            "estado_wisphub": estado_wisphub,
            "router": router,
            "tipo_alerta": tipo,
            "cpu": cpu,
            "problema": problema,
            "causa": causa,
            "solucion": solucion,
            "fecha": fecha,
            "estado_incidencia": estado_dashboard,  
            "prioridad_num": prioridad_final_dashboard,
            "nombre_olt": nombre_olt if nombre_olt else "Sin asignar",
            "id_olt": id_olt if id_olt else 0 
        })
        
    conn.close()
    
    # --- MODIFICACIÓN FINAL DE RETORNO EN JINJA2 ---
    return render_template(
        "dashboard.html", 
        incidencias=lista_incidencias, 
        lista_olts=lista_olts_selector,       # Se usa en el dropdown de filtrado/alertas (solo activas)
        lista_usuarios=lista_usuarios,       # Se usa en el modal de gestión de usuarios
        lista_olts_completa=lista_olts_completa # ⚡ NUEVO: Se usa en el modal "modalOLTs" para renderizar la tabla completa
    )
    
@app.route("/cambiar_estado/<int:id_alerta>", methods=["POST"])
@login_required
def cambiar_estado(id_alerta):
    nuevo_estado_texto = request.form.get("nuevo_estado")
    mapeo_estados_a_wisp = {
        "Nuevo": 1,
        "En progreso": 2,
        "Resuelto": 3,
        "Cerrado": 4
    }
    
    if nuevo_estado_texto in mapeo_estados_a_wisp:
        id_estado_wisp = mapeo_estados_a_wisp[nuevo_estado_texto]
        
        conn = get_db_connection()
        
        # 1. Obtenemos el ID del ticket de WispHub asignado a esta alerta
        with conn.cursor() as cur_select:
            cur_select.execute("""
                SELECT id_ticket_wisphub 
                FROM alertas_rendimiento 
                WHERE id_alerta = %s;
            """, (id_alerta,))
            resultado = cur_select.fetchone()
            
        id_ticket_wisphub = resultado[0] if resultado else None

        # 2. ACTUALIZAMOS EN WISPHUB VÍA API
        if id_ticket_wisphub:
            url_update_ticket = f"https://sandbox-api.wisphub.net/api/tickets/{id_ticket_wisphub}/"
            
            headers = {
                "Authorization": f"Api-Key {WISPHUB_API_KEY}",
                "Content-Type": "application/json",
                "Accept": "application/json"
            }
            
            payload = {
                "estado": id_estado_wisp
            }
            
            try:
                response = requests.patch(url_update_ticket, json=payload, headers=headers, timeout=5)
                if response.status_code in [200, 201]:
                    print(f"✅ Estado sincronizado en WispHub para el ticket {id_ticket_wisphub}")
                else:
                    print(f"❌ WispHub no aceptó el cambio de estado ({response.status_code}): {response.text}")
            except Exception as e:
                print(f"Error crítico de red al actualizar ticket en WispHub: {e}")

        # 3. ACTUALIZACIÓN LOCAL (Mantenemos la BD al día)
        # CORRECCIÓN 2: Eliminado el 'return' erróneo para que este bloque siempre se ejecute correctamente
        with conn.cursor() as cur_update:
            cur_update.execute("""
                UPDATE alertas_rendimiento 
                SET estado_incidencia = %s 
                WHERE id_alerta = %s;
            """, (nuevo_estado_texto, id_alerta))
        
        conn.commit()
        conn.close()
        
    return redirect(url_for("dashboard_general"))

@app.route("/admin/usuarios", methods=["POST"])
@login_required
def gestionar_usuarios():
    if current_user.rol != "admin":
        return "Acceso denegado.", 403
        
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Procesamos el alta del nuevo trabajador
    nuevo_user = request.form.get("username")
    nueva_pass = request.form.get("password")
    # 💡 Ajustado para ser consistente con el campo del formulario
    nombre = request.form.get("nombre_completo") or request.form.get("nombre")
    rol_asignado = request.form.get("rol")
    
    # Encriptación de seguridad para la columna password_hash
    pass_encriptada = generate_password_hash(nueva_pass)
    
    try:
        # ⚡ Corregido: Insertamos en la tabla real 'usuarios' con el orden de tus columnas
        cur.execute("""
            INSERT INTO usuarios_sistema (username, password_hash, nombre_completo, rol, activo) 
            VALUES (%s, %s, %s, %s, TRUE);
        """, (nuevo_user, pass_encriptada, nombre, rol_asignado))
        
        conn.commit()
        flash("Trabajador registrado con éxito.")
    except Exception as e:
        conn.rollback()
        print(f"Error al registrar usuario: {e}")
        flash(f"Error al registrar: {e}")
    finally:
        cur.close()
        conn.close()
    
    # ⚡ Corregido: Redirección al panel general refrescando el modal en vivo
    return redirect(url_for('dashboard_general'))

@app.route("/admin/usuarios/eliminar/<int:id_usuario>", methods=["POST"])
@login_required
def eliminar_usuario(id_usuario):
    # Validamos que sea administrador
    if current_user.rol != "admin":
        return "Acceso denegado.", 403

    # Seguridad: Evita que el admin se borre a sí mismo en caliente
    if id_usuario == getattr(current_user, 'id', None) or id_usuario == getattr(current_user, 'id_usuario', None): 
        flash("No puedes eliminar tu propia cuenta de administrador en uso.")
        return redirect(url_for("dashboard_general")) # ⚡ Corregido a dashboard_general

    conn = get_db_connection()
    cur = conn.cursor()

    try:
        # ⚡ Corregido: Cambiado 'usuarios_sistema' por tu tabla real 'usuarios'
        cur.execute("DELETE FROM usuarios_sistema WHERE id_usuario = %s;", (id_usuario,))
        conn.commit()
        flash("Usuario eliminado de la base de datos.")
    except Exception as e:
        conn.rollback()
        print(f"Error al eliminar usuario: {e}")
        flash(f"Error al intentar eliminar el registro: {e}")
    finally:
        cur.close()
        conn.close()

    # ⚡ Corregido: Regresa al panel principal refrescando la vista correctamente
    return redirect(url_for("dashboard_general"))

@app.route("/admin/olts", methods=["POST"])
@login_required
def gestionar_olts():
    if current_user.rol != "admin":
        return "Acceso denegado.", 403
        
    conn = get_db_connection()
    cur = conn.cursor()
    
    nombre = request.form.get("nombre")
    ip_address = request.form.get("ip_address")
    usuario = request.form.get("usuario")
    contrasenia_plana = request.form.get("contrasenia")
    puerto = request.form.get("puerto") or 22 
    
    dispositivo = {
        "device_type": "mikrotik_routeros",
        "host": ip_address,
        "username": usuario,
        "password": contrasenia_plana,
        "port": int(puerto),
        "timeout": 5
    }
    
    conexion_exitosa = False
    error_ssh = ""
    try:
        ssh = ConnectHandler(**dispositivo)
        ssh.disconnect()
        conexion_exitosa = True
    except Exception as e:
        error_ssh = str(e)

    if conexion_exitosa:
        try:
            contrasenia_encriptada = cipher_suite.encrypt(contrasenia_plana.encode('utf-8')).decode('utf-8')
            cur.execute(
                """INSERT INTO olts (nombre, ip_address, usuario, contrasenia, puerto, estado) 
                    VALUES (%s, %s, %s, %s, %s, TRUE);""", 
                (nombre, ip_address, usuario, contrasenia_encriptada, int(puerto))
            )
            conn.commit()
            flash("¡Conexión SSH verificada y OLT registrada con éxito!", "success")
        except Exception as e:
            conn.rollback()
            flash(f"Error interno al guardar en la BD: {e}", "danger")
    else:
        flash(f"❌ Error de conexión SSH con MikroTik: {error_ssh}", "danger")

    cur.close()
    conn.close()
    # ⚡ Redireccionamos directamente al dashboard general para ver reflejado el cambio dentro del modal
    return redirect(url_for("dashboard_general"))


@app.route("/admin/olts/eliminar/<int:olt_id>", methods=["POST"])
@login_required
def eliminar_olt(olt_id):
    if current_user.rol != "admin":
        return "Acceso denegado.", 403

    conn = get_db_connection()
    cur = conn.cursor()

    try:
        cur.execute("DELETE FROM olts WHERE id = %s;", (olt_id,))
        conn.commit()
        flash("OLT eliminada de la infraestructura.", "success")
    except Exception as e:
        conn.rollback()
        flash(f"Error al eliminar la OLT: {e}", "danger")
    finally:
        cur.close()
        conn.close()
        
    # ⚡ Redirección directa al panel general
    return redirect(url_for("dashboard_general"))


@app.route("/admin/olts/cambiar_estado/<int:olt_id>", methods=["POST"])
@login_required
def cambiar_estado_olt(olt_id):
    if current_user.rol != "admin":
        return "Acceso denegado.", 403
        
    conn = get_db_connection()
    cur = conn.cursor()
    
    try:
        cur.execute("UPDATE olts SET estado = NOT estado WHERE id = %s RETURNING estado;", (olt_id,))
        nuevo_estado = cur.fetchone()[0]
        conn.commit()
        estado_str = "activado" if nuevo_estado else "desactivado"
        flash(f"El equipo ha sido {estado_str} correctamente.", "success")
    except Exception as e:
        conn.rollback()
        flash(f"Error al cambiar el estado: {e}", "danger")
    finally:
        cur.close()
        conn.close()
        
    return redirect(url_for("dashboard_general"))


@app.route("/admin/usuarios/suspender/<int:id_usuario>", methods=["POST"]) # ⚡ Corregido a 'methods' con S
@login_required
def suspender_usuario(id_usuario):
    conn = get_db_connection()
    with conn.cursor() as cur:
        cur.execute("UPDATE usuarios_sistema SET activo = FALSE WHERE id_usuario = %s;", (id_usuario,))
    conn.commit()
    conn.close()
    
    # Redirige al nombre exacto de tu función del panel principal
    return redirect(url_for("dashboard_general"))


@app.route("/admin/usuarios/activar/<int:id_usuario>", methods=["POST"]) # ⚡ Corregido a 'methods' con S
@login_required
def activar_usuario(id_usuario):
    conn = get_db_connection()
    with conn.cursor() as cur:
        cur.execute("UPDATE usuarios_sistema SET activo = TRUE WHERE id_usuario = %s;", (id_usuario,))
    conn.commit()
    conn.close()
    
    return redirect(url_for("dashboard_general"))

@app.route('/admin/olts/editar/<int:id_olt>', methods=['POST'])
def editar_olt(id_olt):
    nombre = request.form.get('nombre')
    ip_address = request.form.get('ip_address')
    usuario = request.form.get('usuario')
    contrasenia = request.form.get('contrasenia')
    puerto = request.form.get('puerto') or 22

    dispositivo = {
        'device_type': 'mikrotik_routeros', 
        'host': ip_address,
        'username': usuario,
        'password': contrasenia,
        'port': int(puerto),
        'timeout': 5 
    }

    try:
        # 1. Validar conexión SSH
        ssh_connect = ConnectHandler(**dispositivo)
        ssh_connect.disconnect()

        # 2. Inicializar la conexión a la base de datos (Ajusta el nombre de tu función)
        conn = get_db_connection() 
        cursor = conn.cursor()

        # 3. Hacer el UPDATE en PostgreSQL
        if contrasenia:
            cursor.execute("""
                UPDATE olts 
                SET nombre=%s, ip_address=%s, usuario=%s, contrasenia=%s, puerto=%s 
                WHERE id=%s
            """, (nombre, ip_address, usuario, contrasenia, puerto, id_olt))
        else:
            cursor.execute("""
                UPDATE olts 
                SET nombre=%s, ip_address=%s, usuario=%s, puerto=%s 
                WHERE id=%s
            """, (nombre, ip_address, usuario, puerto, id_olt))
            
        conn.commit()
        
        # Es buena práctica cerrar el cursor y la conexión al terminar
        cursor.close()
        conn.close()

        flash("Se realizaron los cambios correctamente porque se pudo conectar por SSH.", "success")
    except (NetmikoTimeoutException, NetmikoAuthenticationException):
        flash("No se guardaron los cambios porque no se estableció la conexión SSH.", "error")
        
    except Exception as e:
        flash(f"Error: {str(e)}", "error")

    # Redirección corregida que soluciona el Error 1
    return redirect(url_for('dashboard_general'))# Cambia 'dashboard' por el nombre de tu función de la vista principal

@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Has cerrado sesión correctamente.", "info")
    return redirect(url_for("login"))

if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5000, debug=True)
    #app.run(debug=True, port=5000)
    