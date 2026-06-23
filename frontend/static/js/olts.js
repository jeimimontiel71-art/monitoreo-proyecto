function togglePassword(inputId, iconId) {
                const passwordInput = document.getElementById(inputId);
                const eyeIcon = document.getElementById(iconId);
                
                if (passwordInput.type === "password") {
                    passwordInput.type = "text";
                    eyeIcon.textContent = "visibility_off"; 
                    eyeIcon.style.color = "#2b6cb0";
                } else {
                    passwordInput.type = "password";
                    eyeIcon.textContent = "visibility";
                    eyeIcon.style.color = "#718096";
                }
            }