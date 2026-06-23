function togglePassword(inputId, iconId) {
                const passwordInput = document.getElementById(inputId);
                const eyeIcon = document.getElementById(iconId);
                
                if (passwordInput.type === "password") {
                    passwordInput.type = "text";
                    // Cambia el texto interno al nombre del icono de ojo tachado
                    eyeIcon.textContent = "visibility_off"; 
                    eyeIcon.style.color = "#2b6cb0"; // Opcional: cambia a azul cuando la contraseña se está viendo
                } else {
                    passwordInput.type = "password";
                    // Vuelve al ojo normal
                    eyeIcon.textContent = "visibility";
                    eyeIcon.style.color = "#718096"; // Vuelve al gris original
                }
            }