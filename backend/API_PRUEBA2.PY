import re
import time
import requests
from netmiko import ConnectHandler
import psycopg2
from google import genai
from google.genai import types
import json
import os
from cryptography.fernet import Fernet
from dotenv import load_dotenv

# Obtén la ruta donde está el script actual
ruta_prompt = "/app/backend/prompt.txt"

try:
    with open(ruta_prompt, 'r', encoding='utf-8') as file:
        mi_prompt = file.read()
    print("¡Archivo cargado exitosamente!")
except FileNotFoundError:
    print(f"ERROR CRÍTICO: No se encontró el archivo en {ruta_prompt}")
    # Esto te dirá qué está viendo realmente el script
    print("Directorio de trabajo actual:", os.getcwd())

load_dotenv("clave.env")

LLAVE_SECRETA = os.getenv("CLAVE_ENCRIPCION")
if not LLAVE_SECRETA:
    raise ValueError("⚠️ No se encontró CLAVE_ENCRIPCION en clave.env")
cipher_suite = Fernet(LLAVE_SECRETA.encode())

DB_HOST = "postgres_db" #192.168.20.202
DB_NAME = "isp_db"
DB_USER = "jeimi"
DB_PASS = "montiel18"
DB_PORT = 5432

GEMINI_API_KEY = "AIzaSyDobjFb95AJk_-jTN4MAyDK4vMWy1AfoAM"
API_TOKEN = "kvgI3YjV.COKXJ8WZmY5k1CJwT68PvCWybVjKZV0G"
API_URL = "https://sandbox-api.wisphub.net/api/clientes/"

headers = {
    "Authorization": f"Api-Key {API_TOKEN}",
    "Content-Type": "application/json"
}

ai_client = genai.Client(api_key=GEMINI_API_KEY)

def analizar_falla_con_historial_gemini(id_cliente, motivo, hardware_actual, registros_anteriores):
    """
    Lee el prompt estructurado desde un archivo TXT externo, inyecta la telemetría
    y obliga a Gemini a responder en formato JSON limpio.
    """
    print(f"Gemini analizando comportamiento histórico numérico del Cliente #{id_cliente}...")
    
    bloque_historial = ""
    if registros_anteriores:
        for reg in registros_anteriores:
            fecha, cpu, mem_libre = reg
            hora_str = fecha.strftime("%H:%M (Fecha: %Y-%m-%d)")
            bloque_historial += f"- Hora: {hora_str} -> CPU: {cpu}%, RAM Libre: {mem_libre} MiB\n"
    else:
        bloque_historial = "- No hay registros previos guardados en las últimas dos semanas.\n"

    try:
        directorio_actual = os.path.dirname(os.path.abspath(__file__))
        ruta_prompt = os.path.join(directorio_actual, "prompt.txt")
        with open(ruta_prompt, "r", encoding="utf-8") as archivo:
            prompt_base = archivo.read()
    except FileNotFoundError:
        print("Error: No se encontró el archivo 'prompt.txt'.")
        return "Error: Archivo de prompt no encontrado."

    prompt_final = prompt_base.format(
        id_cliente=id_cliente,
        motivo=motivo,
        cpu_actual=hardware_actual['cpu'],
        ram_actual=hardware_actual['free_mem'],
        bloque_historial=bloque_historial
    )
    
    try:
        response = ai_client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt_final,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.2
            )
        )
        
        texto_limpio = response.text.strip()
        if texto_limpio.startswith("```"):
            partes = texto_limpio.split("```")
            if len(partes) > 2:
                texto_limpio = partes[1]
                if texto_limpio.startswith("json"):
                    texto_limpio = texto_limpio[4:]
                texto_limpio = texto_limpio.strip()
        
        return texto_limpio

    except Exception as e:
        if "503" in str(e) or "UNAVAILABLE" in str(e):
            print("⚠️ Google AI Studio rechazó la solicitud por alta demanda.")
            return '{"error": "Servidor de IA saturado temporalmente (Error 503)."}'
        return f'{{"error": "Error inesperado en Gemini: {str(e)}"}}'

def normalizar_mac_sn(texto):
    if not texto:
        return ""
    return re.sub(r'[^a-zA-Z0-9]', '', str(texto)).lower()


def obtener_datos_router(host, user, password, port):
    print(f"Conectando al router MikroTik vía SSH (Netmiko): {host}")
    interfaces_dict = {}
    datos_hardware = {"cpu": 0, "free_mem": 0.0, "total_mem": 0.0}
    
    dispositivo = {
        'device_type': 'mikrotik_routeros',
        'host': host,
        'username': user,
        'password': password,
        'port': port,
        'global_delay_factor': 2,
        'session_timeout': 60
    }
    
    try:
        ssh = ConnectHandler(**dispositivo)
        comando_interfaces = "/interface print detail without-paging"
        salida_interfaces = ssh.send_command(comando_interfaces)
        patron_interfaz = re.compile(r'name="([^"]+)"(.*?)(mac-address=([0-9a-fA-F:]+))')
        
        for coincidencia in patron_interfaz.finditer(salida_interfaces):
            nombre = coincidencia.group(1)
            mac = coincidencia.group(4)
            if mac and mac != "00:00:00:00:00:00":
                mac_normalizada = normalizar_mac_sn(mac)
                interfaces_dict[mac_normalizada] = {
                    "nombre_router": nombre,
                    "mac_original": mac
                }
        
        comando_recursos = "/system resource print"
        salida_recursos = ssh.send_command(comando_recursos)
        
        free_mem_match = re.search(r'free-memory:\s*([\d\.]+)(KiB|MiB|GiB|B)', salida_recursos)
        total_mem_match = re.search(r'total-memory:\s*([\d\.]+)(KiB|MiB|GiB|B)', salida_recursos)
        cpu_match = re.search(r'cpu-load:\s*(\d+)%', salida_recursos)
        
        def convertir_a_mib(valor, unidad):
            v = float(valor)
            if unidad == "B": return v / (1024**2)
            elif unidad == "KiB": return v / 1024
            elif unidad == "GiB": return v * 1024
            return v

        if free_mem_match and total_mem_match:
            datos_hardware["free_mem"] = round(convertir_a_mib(free_mem_match.group(1), free_mem_match.group(2)), 1)
            datos_hardware["total_mem"] = round(convertir_a_mib(total_mem_match.group(1), total_mem_match.group(2)), 1)
            
        if cpu_match:
            datos_hardware["cpu"] = int(cpu_match.group(1))

        ssh.disconnect()
        print(f"-> Se cargaron {len(interfaces_dict)} interfaces del router.\n")
        return interfaces_dict, datos_hardware

    except Exception as e:
        print(f"Error al conectar o leer el MikroTik ({host}) vía Netmiko: {e}")
        return {}, datos_hardware

def procesar_y_guardar_datos_por_olt(id_olt, nombre_olt, host, user, password, port, servicios_api):
    interfaces_mikrotik, hardware = obtener_datos_router(host, user, password, port)
    if not interfaces_mikrotik:
        print(f"⚠️ No se pudo obtener la información base de la OLT: {nombre_olt}. Saltando equipo.")
        return

    print("Conectando a la base de datos PostgreSQL...")
    try:
        conn = psycopg2.connect(host=DB_HOST, database=DB_NAME, user=DB_USER, password=DB_PASS, port=DB_PORT)
        cur = conn.cursor()

        sql_upsert_cliente = """
            INSERT INTO clientes_estados_actual (id_cliente, nombre, estado, sn_onu, nombre_router, mac_router, id_olt)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (id_cliente) DO UPDATE SET
                nombre = EXCLUDED.nombre, 
                estado = EXCLUDED.estado, 
                sn_onu = EXCLUDED.sn_onu, 
                nombre_router = EXCLUDED.nombre_router, 
                mac_router = EXCLUDED.mac_router,
                id_olt = EXCLUDED.id_olt;
        """
        sql_insert_historial = """
            INSERT INTO historial_monitoreo (id_cliente, cpu_load, free_memory_mib, total_memory_mib, id_olt)
            VALUES (%s, %s, %s, %s, %s) RETURNING id_historial;
        """
        sql_insert_alerta = """
            INSERT INTO alertas_rendimiento (id_cliente, id_historial, tipo_alerta, cpu_load_actual, free_memory_actual, informe_ia, id_olt)
            VALUES (%s, %s, %s, %s, %s, %s, %s);
        """

        sql_select_historial_cliente = """
            SELECT fecha_registro, cpu_load, free_memory_mib
            FROM historial_monitoreo 
            WHERE id_cliente = %s AND id_olt = %s
            ORDER BY fecha_registro DESC 
            LIMIT 5;
        """
        
        sql_verificar_alerta_pendiente = """
        SELECT COUNT(*) 
        FROM alertas_rendimiento 
        WHERE id_cliente = %s 
            AND ticket_enviado = FALSE 
            AND fecha_alerta >= CURRENT_DATE;
        """

        coincidencias = 0
        alertas_disparadas = 0
        
        generar_alerta = False
        motivo_alerta = ""
        if hardware["cpu"] > 5 and hardware["free_mem"] < 900:
            generar_alerta = True
            motivo_alerta = "CPU Alto y Memoria Baja"
        elif hardware["cpu"] > 5:
            generar_alerta = True
            motivo_alerta = "CPU Alto"
        elif hardware["free_mem"] < 900:
            generar_alerta = True
            motivo_alerta = "Memoria Baja"

        for item in servicios_api:
            sn = item.get("sn_onu") or item.get("sn")
            if not sn:
                continue
                
            id_cliente = int(item.get("id_servicio") or item.get("id"))
            nombre_cliente = item.get("nombre") or "Sin Usuario"
            estado = item.get("estado") or "Sin estado"
            sn_normalizado = normalizar_mac_sn(sn)
            
            if sn_normalizado in interfaces_mikrotik:
                datos_router = interfaces_mikrotik[sn_normalizado]
                nom_router = datos_router["nombre_router"]
                mac_router = datos_router["mac_original"]
                coincidencias += 1
                
                try:
                    cur.execute(sql_upsert_cliente, (
                        id_cliente, nombre_cliente, estado, sn, nom_router, mac_router, id_olt
                    ))
                    
                    cur.execute(sql_select_historial_cliente, (id_cliente, id_olt))
                    historial_previo = cur.fetchall()
                    
                    cur.execute(sql_insert_historial, (id_cliente, hardware["cpu"], hardware["free_mem"], hardware["total_mem"], id_olt))
                    id_historial_generado = cur.fetchone()[0]
                    
                    if generar_alerta:
                    # Ejecutamos la consulta para ver si ya se guardó una alerta hoy que no se ha enviado a WispHub
                        cur.execute(sql_verificar_alerta_pendiente, (id_cliente,))
                        ya_tiene_alerta_hoy = cur.fetchone()[0] > 0

                        if ya_tiene_alerta_hoy:
                            print(f"-> Cliente {id_cliente}: Ya se generó alerta de rendimiento el día de hoy. Omitiendo duplicado.")
                        else:
                            # Si no tiene alertas hoy, se le pide el análisis a Gemini de manera normal
                            prediccion_ia = analizar_falla_con_historial_gemini(
                                id_cliente, motivo_alerta, hardware, historial_previo
                            )

                            # ¡Ojo aquí! Esto ya se metió al else:
                            cur.execute(sql_insert_alerta, (
                                id_cliente, id_historial_generado, motivo_alerta, hardware["cpu"], hardware["free_mem"], prediccion_ia, id_olt
                            ))
                            alertas_disparadas += 1

                            print(f"\n⚡ Alerta Nueva - Cliente {id_cliente} en OLT")
                            try:
                                res_json = json.loads(prediccion_ia)
                                print(f"Cambio: {res_json.get('explicacion_cambio')}")
                                print(f"Causa: {res_json.get('causa')}")
                                print(f"Solución: {res_json.get('solucion_sugerida')}")
                                print(f"Prioridad: {res_json.get('prioridad')}")
                            except Exception:
                                print(f"Respuesta IA (Raw): {prediccion_ia}")

                            time.sleep(8)  # Pausa para evitar saturar la IA con muchas solicitudes seguidas
            
                except Exception as error_cliente:
                    print(f"⚠️ Saltando Cliente #{id_cliente} por error en su procesamiento: {error_cliente}")
                    conn.rollback()
                    continue

        cur.execute("DELETE FROM historial_monitoreo WHERE fecha_registro < NOW() - INTERVAL '14 days';")
        conn.commit()
        
        print("-" * 80)
        print(f"¡Sincronización Terminada para {nombre_olt}!")
        print(f"Clientes mapeados: {coincidencias} | Alertas guardadas: {alertas_disparadas}")
        print("-" * 80)

        cur.close()
        conn.close()
                
    except Exception as e:
        print(f"❌ Error en la ejecución de base de datos para la OLT {nombre_olt}: {e}")


def ejecutar_orquestador():
    print(f"Conectando a la API Web para descargar servicios: {API_URL}")
    try:
        response = requests.get(API_URL, headers=headers, timeout=12)
        if response.status_code != 200:
            print(f"Error al consultar la API Web ({response.status_code}): {response.text}")
            return
            
        datos_api = response.json()
        servicios_api = datos_api.get("results", []) if isinstance(datos_api, dict) else datos_api
        print(f"Descargados {len(servicios_api)} servicios base para cotejar.\n")
        
    except requests.exceptions.RequestException as e:
        print(f"Error crítico de red con la API Web: {e}")
        return

    try:
        conn = psycopg2.connect(host=DB_HOST, database=DB_NAME, user=DB_USER, password=DB_PASS, port=DB_PORT)
        cur = conn.cursor()
        cur.execute("SELECT id, nombre, ip_address, usuario, contrasenia, puerto FROM olts WHERE estado = TRUE;")
        lista_olts = cur.fetchall()
        cur.close()
        conn.close()
        
        if not lista_olts:
            print("⚠️ El administrador no ha configurado ninguna OLT activa en la base de datos.")
            return

        print(f"📡 Iniciando escaneo general. Se encontraron {len(lista_olts)} OLTs para analizar...")
        
        for olt in lista_olts:
            id_olt, nombre, ip, usuario, contrasenia_bd, puerto = olt
            print(f"\n[PROCESANDO NODO] -> {nombre} ({ip})")
            
            try:
                contrasenia_bytes = contrasenia_bd.encode('utf-8') if isinstance(contrasenia_bd, str) else contrasenia_bd
                contrasenia_plana = cipher_suite.decrypt(contrasenia_bytes).decode('utf-8')
                
            except Exception as crypto_error:
                print(f"❌ Error al desencriptar contraseña de {nombre}: {crypto_error}")
                print("Saltando este nodo para evitar bloqueos de SSH.")
                continue
            
            procesar_y_guardar_datos_por_olt(
                id_olt=id_olt,
                nombre_olt=nombre,
                host=ip,
                user=usuario,
                password=contrasenia_plana,
                port=puerto,
                servicios_api=servicios_api
            )
            
    except Exception as e:
        print(f"Error general en el orquestador de base de datos: {e}")


if __name__ == "__main__":
    ejecutar_orquestador()