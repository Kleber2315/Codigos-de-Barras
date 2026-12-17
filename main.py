
import customtkinter as ctk
from vistas.principal import VentanaPrincipal

# Configuración visual
ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

# Inicio de la aplicación
if __name__ == "__main__":
    app = VentanaPrincipal()
    app.mainloop()
