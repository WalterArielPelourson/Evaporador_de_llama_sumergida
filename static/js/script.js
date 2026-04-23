// Este archivo puede contener scripts JavaScript personalizados para tu aplicación.
// Por ejemplo, para interactividad adicional, validaciones del lado del cliente, etc.

document.addEventListener('DOMContentLoaded', function() {
    // Código JavaScript que se ejecuta una vez que el DOM está completamente cargado.
    console.log("¡La aplicación web de Flask está lista!");

    // Ejemplo: Cerrar automáticamente las alertas de Bootstrap después de 5 segundos
    setTimeout(function() {
        let alerts = document.querySelectorAll('.alert');
        alerts.forEach(function(alertElement) {
            // Verifica si el elemento tiene la clase 'fade' de Bootstrap para alerts
            if (alertElement.classList.contains('fade')) {
                let bootstrapAlert = new bootstrap.Alert(alertElement);
                bootstrapAlert.close();
            }
        });
    }, 5000); // 5000 milisegundos = 5 segundos
});