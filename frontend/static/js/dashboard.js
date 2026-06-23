// =========================================================================
// 1. MOTOR DE FILTRADO COMBINADO E INTELIGENTE (ALERTAS DE RED)
// =========================================================================

function filtrarTiempo(rango, elemento) { 
    const filaMensajeExistente = document.querySelector('.no-datos-row');
    if (filaMensajeExistente) filaMensajeExistente.remove();

    if (elemento && elemento.tagName === 'BUTTON') {
        document.querySelectorAll('.btn-filtro-tiempo').forEach(btn => btn.classList.remove('active'));
        elemento.classList.add('active');
    } else if (elemento && elemento.tagName === 'SELECT') {
        elemento.value = rango;
    }
    
    const inputLibre = document.getElementById('buscar-fecha-libre');
    if (inputLibre) inputLibre.value = '';

    const selectPrioridad = document.getElementById('buscar-prioridad');
    if (selectPrioridad) selectPrioridad.value = 'todos';

    const hoy = new Date();
    hoy.setHours(0, 0, 0, 0);

    const filas = document.querySelectorAll('tbody tr');
    let filasVisibles = 0; // <tr> Contador para rastrear si quedan filas en pantalla

    filas.forEach(fila => {
        const fechaStr = fila.getAttribute('data-fecha');
        if (!fechaStr) return;

        const [anio, mes, dia] = fechaStr.split('-').map(Number);
        const fechaFila = new Date(anio, mes - 1, dia);
        fechaFila.setHours(0, 0, 0, 0);

        const diferenciaTiempo = hoy - fechaFila;
        const diferenciaDias = Math.round(diferenciaTiempo / (1000 * 60 * 60 * 24));

        // Evaluamos el rango e incrementamos el contador cuando la fila se muestra
        if (rango === 'todos') {
            fila.style.display = '';
            filasVisibles++;
        } else if (rango === 'ayer' && diferenciaDias === 1) {
            fila.style.display = '';
            filasVisibles++;
        } else if (rango === 'semana' && diferenciaDias <= 7) {
            fila.style.display = '';
            filasVisibles++;
        } else if (rango === 'quincena' && diferenciaDias <= 15) {
            fila.style.display = '';
            filasVisibles++;
        } else if (rango === 'mes' && diferenciaDias <= 30) {
            fila.style.display = '';
            filasVisibles++;
        } else {
            fila.style.display = 'none';
        }
    });

    // 🔴 NUEVO: Si no hay resultados para este rango de tiempo, insertamos la alerta
    if (filasVisibles === 0) {
        const tbody = document.querySelector('tbody');
        if (tbody) {
            // Detecta el número de columnas para que el diseño no se rompa
            const numeroColumnas = document.querySelectorAll('thead th').length || 5; 
            
            const filaMensaje = document.createElement('tr');
            filaMensaje.className = 'no-datos-row';
            filaMensaje.innerHTML = `
                <td colspan="${numeroColumnas}" style="text-align: center; padding: 20px; color: #718096; font-weight: 500; background-color: #f7fafc;">
                    🔍 No se encontraron registros en el rango de tiempo seleccionado.
                </td>
            `;
            tbody.appendChild(filaMensaje);
        }
    }
}

function filtrarFechaLibre(fechaSeleccionada) {
    const filaMensajeExistente = document.querySelector('.no-datos-row');
    if (filaMensajeExistente) filaMensajeExistente.remove();

    if (!fechaSeleccionada) {
        const selectTiempo = document.getElementById('filtroTiempo');
        if (selectTiempo) selectTiempo.value = 'todos';
    }

    const selectPrioridad = document.getElementById('buscar-prioridad');
    if (selectPrioridad) selectPrioridad.value = 'todos';

    const filas = document.querySelectorAll('tbody tr');
    let filasVisibles = 0; // <tr> Contador para saber cuántas filas quedan visibles

    filas.forEach(fila => {
        if (!fechaSeleccionada) {
            fila.style.display = '';
            filasVisibles++; // Contamos la fila
            return;
        }

        const fechaFila = fila.getAttribute('data-fecha');
        if (fechaFila === fechaSeleccionada) {
            fila.style.display = '';
            filasVisibles++; // Contamos la fila
        } else {
            fila.style.display = 'none';
        }
    });

    // 🔴 NUEVO: Si no quedó ninguna fila visible, creamos el mensaje de alerta
    if (filasVisibles === 0) {
        const tbody = document.querySelector('tbody');
        if (tbody) {
            // Buscamos cuántas columnas tiene tu tabla para que el mensaje ocupe todo el ancho
            const numeroColumnas = document.querySelectorAll('thead th').length || 5; 
            
            const filaMensaje = document.createElement('tr');
            filaMensaje.className = 'no-datos-row';
            filaMensaje.innerHTML = `
                <td colspan="${numeroColumnas}" style="text-align: center; padding: 20px; color: #718096; font-weight: 500; background-color: #f7fafc;">
                    🔍 No se encontraron registros para la fecha seleccionada.
                </td>
            `;
            tbody.appendChild(filaMensaje);
        }
    }
}

// 💡 Función maestra para que OLT y Prioridad no rompan los filtros del otro
function aplicarFiltrosCruzados() {
    const mensajesViejos = document.querySelectorAll('.no-datos-row');
    mensajesViejos.forEach(msg => msg.remove());

    const selectPrioridad = document.getElementById('buscar-prioridad');
    const selectOlt = document.getElementById('filtrar_olt'); 

    const prioridadSeleccionada = selectPrioridad ? selectPrioridad.value.trim().toLowerCase() : 'todos';
    const oltSeleccionada = selectOlt ? String(selectOlt.value).trim().toLowerCase() : 'todas';

    const filas = document.querySelectorAll('tbody tr');
    let filasVisibles = 0;

    filas.forEach(fila => {
        if (fila.classList.contains('no-datos-row')) return;

        const prioridadFila = fila.getAttribute('data-prioridad') ? fila.getAttribute('data-prioridad').trim().toLowerCase() : '';
        const idOltFila = fila.getAttribute('data-olt-id') ? String(fila.getAttribute('data-olt-id')).trim().toLowerCase() : '';

        const cumplePrioridad = (prioridadSeleccionada === 'todos' || prioridadFila === prioridadSeleccionada);
        const cumpleOlt = (oltSeleccionada === 'todas' || oltSeleccionada === '' || idOltFila === oltSeleccionada);

        if (cumplePrioridad && cumpleOlt) {
            fila.style.display = '';
            filasVisibles++;
        } else {
            fila.style.display = 'none';
        }
    });

    if (filasVisibles === 0) {
        const tbody = document.querySelector('tbody');
        if (tbody) {
            const numeroColumnas = document.querySelectorAll('thead th').length || 10;
            const filaMensaje = document.createElement('tr');
            filaMensaje.className = 'no-datos-row';
            filaMensaje.innerHTML = `<td colspan="${numeroColumnas}" style="text-align: center; padding: 30px; color: #718096; background-color: #f7fafc; font-weight: 500;">🔍 No se encontraron alertas con los criterios seleccionados</td>`;
            tbody.appendChild(filaMensaje);
        }
    }
}

function filtrarPorPrioridad(prioridadSeleccionada) {
    aplicarFiltrosCruzados();
}

function filtrarPorOlt(idOltSeleccionada) {
    aplicarFiltrosCruzados();
}

// =========================================================================
// 2. CONTROLADORES DE MODALES FLOTANTES (UI ACCIONES)
// =========================================================================

function abrirModal(idModal) {
    const modal = document.getElementById(idModal);
    if (modal) {
        modal.style.display = 'flex';
        localStorage.setItem('modalActivo', idModal); // Conserva el modal abierto tras recargas de Flask
    }
}

function cerrarModal(idModal) {
    const modal = document.getElementById(idModal);
    if (modal) {
        modal.style.display = 'none';
        localStorage.removeItem('modalActivo'); 
    }
}

// Cerrar modales haciendo clic afuera de la caja (en la capa oscura overlay)
window.addEventListener('click', function(event) {
    if (event.target.classList.contains('modal-overlay')) {
        event.target.style.display = 'none';
        localStorage.removeItem('modalActivo');
    }
});

// =========================================================================
// 3. EVENTOS DOMContentLoaded (INICIALIZACIÓN DEL SISTEMA)
// =========================================================================

document.addEventListener("DOMContentLoaded", function() {
    
    // Reabrir modal de forma automática si la sesión local indica que estaba activo
    const modalActivo = localStorage.getItem('modalActivo');
    if (modalActivo && document.getElementById(modalActivo)) {
        document.getElementById(modalActivo).style.display = 'flex';
    }
    
    // --- 👁️ FUNCIONALIDAD REPARADA DEL OJITO (CONTRASEÑA) ---
    const togglePasswordBtn = document.getElementById('togglePassword');
    const passwordInput = document.getElementById('password');

    if (togglePasswordBtn && passwordInput) {
        togglePasswordBtn.addEventListener('click', function () {
            if (passwordInput.type === 'password') {
                passwordInput.type = 'text';
                this.classList.add('active'); // Aplica color azul del CSS
                this.innerHTML = `
                    <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                        <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"></path>
                        <line x1="1" y1="1" x2="23" y2="23"></line>
                    </svg>
                `;
            } else {
                passwordInput.type = 'password';
                this.classList.remove('active');
                this.innerHTML = `
                    <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                        <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"></path>
                        <circle cx="12" cy="12" r="3"></circle>
                    </svg>
                `;
            }
        });
    }
});

// =========================================================================
// 4. EDICIÓN ASÍNCRONA DE USUARIOS (FETCH API / POST RE-ENRUTADO)
// =========================================================================

function cargarDatosEditar(idUsuario) {
    fetch(`/admin/usuarios/editar/${idUsuario}`)
        .then(response => response.json())
        .then(data => {
            if (data.error) {
                alert(data.error);
                return;
            }
            
            // 1. Rellenamos los inputs del modal con la respuesta JSON del servidor
            document.getElementById('idUsuarioEditar').value = data.id_usuario;
            document.getElementById('inputNombre').value = data.nombre_completo;
            document.getElementById('inputUsername').value = data.username;
            document.getElementById('selectRol').value = data.rol;
            
            // 2. La contraseña pasa a ser opcional al editar
            const passInput = document.getElementById('password');
            if (passInput) {
                passInput.removeAttribute('required');
                passInput.placeholder = "(Dejar en blanco para conservar)";
            }
            
            // 3. Cambiamos dinámicamente la acción del formulario hacia la ruta de edición
            const formModal = document.getElementById('formUsuariosModal');
            if (formModal) formModal.action = `/admin/usuarios/editar/${idUsuario}`;
            
            // 4. Ajustes estéticos en el botón de submit para denotar el estado de "Edición"
            const btnSubmit = document.getElementById('btnSubmitUsuariosForm');
            if (btnSubmit) {
                btnSubmit.innerText = "Guardar Cambios del Trabajador";
                btnSubmit.style.background = "#3182ce"; 
            }
        })
        .catch(error => console.error("Error al sincronizar datos del usuario:", error));
}

// 📡 Auto-abrir el modal de OLTs si venimos de un intento fallido o exitoso de gestión
document.addEventListener("DOMContentLoaded", function() {
    // 1. Detectar si hay mensajes de OLT/SSH en la página
    const alertasExistentes = document.querySelectorAll('[data-tipo="alerta-olt"]');
    
    if (alertasExistentes.length > 0) {
        // Si hay una alerta de OLT, abrimos el modal automáticamente
        if (typeof abrirModal === "function") {
            abrirModal('modalOLTs');
        }

        // ⏱️ Desvanecer y borrar las alertas automáticamente después de 5 segundos
        setTimeout(() => {
            alertasExistentes.forEach(alerta => {
                alerta.style.transition = "opacity 0.5s ease";
                alerta.style.opacity = "0";
                setTimeout(() => alerta.remove(), 500); // La elimina por completo del DOM
            });
        }, 5000);
    }

    // 🧼 LIMPIEZA ACTIVA AL REINTEGRAR: 
    // Cuando el usuario envíe el formulario para una NUEVA conexión, borramos el mensaje viejo al instante
    const formularioOLT = document.querySelector('#modalOLTs form');
    if (formularioOLT) {
        formularioOLT.addEventListener("submit", function() {
            const alertasViejas = document.querySelectorAll('[data-tipo="alerta-olt"]');
            alertasViejas.forEach(alerta => alerta.remove());
        });
    }
});

function abrirEditarOLT(id, nombre, ip, usuario, puerto) {
    // 1. Cambiamos el título del modal para saber qué ID editamos
    document.getElementById('editModalTitle').innerText = `📝 Editar OLT / Router #${id}`;
    
    // 2. IMPORTANTE: Cambiamos el 'action' del formulario para que apunte a la ruta de Flask con el ID correcto
    document.getElementById('formEditarOLT').action = `/admin/olts/editar/${id}`;
    
    // 3. Rellenamos los campos del modal con los datos actuales de la fila
    document.getElementById('edit_nombre').value = nombre;
    document.getElementById('edit_ip').value = ip;
    document.getElementById('edit_usuario').value = usuario;
    document.getElementById('edit_puerto').value = puerto || 22;
    
    // 👇 IMPLEMENTA ESTA RESTRUCTURACIÓN AQUÍ PARA REINICIAR EL OJO 👇
    const inputPass = document.getElementById('edit_contrasenia');
    if (inputPass) {
        inputPass.type = 'password'; // Asegura que inicie oculto (puntos)
        inputPass.value = '';        // Limpia cualquier residuo de texto
        
        // Buscamos el botón del ojo que está justo al lado de este input y reiniciamos su SVG
        const botonOjo = inputPass.nextElementSibling;
        if (botonOjo && botonOjo.classList.contains('btn-toggle-password')) {
            botonOjo.innerHTML = `
                <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"></path>
                    <circle cx="12" cy="12" r="3"></circle>
                </svg>
            `;
        }
    }
    // 👆 -------------------------------------------------------- 👆

    // 4. Mostramos el modal de edición en pantalla
    const modalEdit = document.getElementById('modalEditarOLT');
    if (modalEdit) {
        modalEdit.style.display = 'flex';
    }
}

function cerrarModal(idModal) {
    const modal = document.getElementById(idModal);
    if (modal) modal.style.display = 'none';
}

function togglePasswordSVG(inputId, button) {
    const passwordInput = document.getElementById(inputId);
    
    if (passwordInput) {
        if (passwordInput.type === 'password') {
            // 1. Cambiar a texto plano para que se vea la contraseña
            passwordInput.type = 'text';
            
            // 2. Cambiar al SVG del ojo tachado
            button.innerHTML = `
                <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"></path>
                    <line x1="1" y1="1" x2="23" y2="23"></line>
                </svg>
            `;
        } else {
            // 1. Volver a ocultar la contraseña
            passwordInput.type = 'password';
            
            // 2. Restaurar al SVG del ojo abierto
            button.innerHTML = `
                <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"></path>
                    <circle cx="12" cy="12" r="3"></circle>
                </svg>
            `;
        }
    } else {
        console.error("No se encontró ningún input con el ID:", inputId);
    }
}