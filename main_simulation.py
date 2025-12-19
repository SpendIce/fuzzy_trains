import tkinter as tk
from tkinter import ttk, simpledialog, messagebox
import math

# Importamos los módulos del backend
from railway_network import RailwayNetwork
from train_agent import TrainAgent


class RailwayGUI:
    """
    Controlador principal con capacidades de EDICIÓN y GESTIÓN DE RUTAS.
    Cumple con los requisitos de 'Route Management' y 'Interactive Expansion' [cite: 237-248].
    """

    def __init__(self, root):
        self.root = root
        self.root.title("Gestor Ferroviario Borroso - Modo Edición")
        self.root.geometry("1400x900")

        # Configuración de Simulación
        self.is_running = False
        self.dt = 1
        self.refresh_rate = 50

        # Estado del Editor
        self.edit_mode = None  # None, 'NODE', 'EDGE'
        self.edge_start_node = None  # Para recordar el primer clic al crear vías

        # Backend
        self.network = RailwayNetwork()
        self.trains = []
        self.selected_train = None

        # Construir UI
        self._build_layout()

        # Cargar red inicial
        self._setup_demo_network()
        self._draw_network_static()

    def _build_layout(self):
        # --- Panel Izquierdo (Canvas) ---
        self.left_panel = tk.Frame(self.root, bg="#202020")
        self.left_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(self.left_panel, bg="#202020", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # Eventos del Mouse
        self.canvas.bind("<Button-1>", self.on_canvas_click)

        # --- Panel Derecho (Controles) ---
        self.right_panel = tk.Frame(self.root, width=350, bg="#e0e0e0")
        self.right_panel.pack(side=tk.RIGHT, fill=tk.Y)

        # 1. Controles de Simulación
        sim_frame = tk.LabelFrame(self.right_panel, text="Simulación", padx=10, pady=10)
        sim_frame.pack(fill=tk.X, padx=5, pady=5)

        self.btn_start = ttk.Button(sim_frame, text="Iniciar / Pausar", command=self.toggle_simulation)
        self.btn_start.pack(fill=tk.X, pady=2)

        # 2. Herramientas de Edición (NUEVO)
        edit_frame = tk.LabelFrame(self.right_panel, text="Editor de Red", padx=10, pady=10)
        edit_frame.pack(fill=tk.X, padx=5, pady=5)

        self.btn_add_node = ttk.Button(edit_frame, text="Añadir Estación/Nodo", command=self.set_mode_node)
        self.btn_add_node.pack(fill=tk.X, pady=2)

        self.btn_add_edge = ttk.Button(edit_frame, text="Conectar Nodos (Vía)", command=self.set_mode_edge)
        self.btn_add_edge.pack(fill=tk.X, pady=2)

        ttk.Button(edit_frame, text="Cancelar Acción", command=self.reset_mode).pack(fill=tk.X, pady=5)

        self.lbl_status = tk.Label(edit_frame, text="Modo: Navegación", fg="blue")
        self.lbl_status.pack(pady=2)

        # 3. Despacho de Trenes (MEJORADO)
        train_frame = tk.LabelFrame(self.right_panel, text="Gestión de Trenes", padx=10, pady=10)
        train_frame.pack(fill=tk.X, padx=5, pady=5)

        ttk.Button(train_frame, text="Despachar Tren (Ruta Manual)", command=self.spawn_custom_train).pack(fill=tk.X,
                                                                                                           pady=2)

        # 4. Inspector (Igual que antes)
        self.inspector_frame = tk.LabelFrame(self.right_panel, text="Inspector de Decisiones", padx=10, pady=10)
        self.inspector_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.lbl_train_id = tk.Label(self.inspector_frame, text="Seleccione un tren...", font=("Arial", 12, "bold"))
        self.lbl_train_id.pack(anchor="w")

        self.lbl_telemetry = tk.Label(self.inspector_frame, text="", justify=tk.LEFT, font=("Courier", 9))
        self.lbl_telemetry.pack(anchor="w", pady=5)

        self.rule_canvas = tk.Canvas(self.inspector_frame, height=400, bg="white")
        self.rule_canvas.pack(fill=tk.BOTH, expand=True, pady=5)

    # --- LÓGICA DE EDICIÓN ---

    def set_mode_node(self):
        self.edit_mode = 'NODE'
        self.lbl_status.config(text="Modo: AÑADIR NODO (Click en mapa)", fg="red")

    def set_mode_edge(self):
        self.edit_mode = 'EDGE'
        self.edge_start_node = None
        self.lbl_status.config(text="Modo: CONECTAR (Click Nodo A)", fg="red")

    def reset_mode(self):
        self.edit_mode = None
        self.edge_start_node = None
        self.lbl_status.config(text="Modo: Navegación", fg="blue")
        self._draw_network_static()  # Limpiar selecciones visuales

    def on_canvas_click(self, event):
        """Manejador central de clics según el modo actual."""
        x, y = event.x, event.y

        if self.edit_mode == 'NODE':
            self._create_node_interaction(x, y)

        elif self.edit_mode == 'EDGE':
            self._create_edge_interaction(x, y)

        else:
            # Modo Navegación (Seleccionar trenes)
            self._select_train_interaction(x, y)

    def _create_node_interaction(self, x, y):
        # Pedir datos básicos
        node_id = len(self.network.nodes) + 1
        # Usar dialogos simples para no complicar la UI
        tipo = simpledialog.askstring("Nuevo Nodo", "Tipo (Station / Switch):", initialvalue="Switch")

        if tipo:
            if tipo.lower() not in ['station', 'switch']: tipo = 'Switch'
            self.network.add_node(node_id, x, y, tipo.capitalize())
            self._draw_network_static()
            print(f"Nodo {node_id} creado en ({x},{y})")

    def _create_edge_interaction(self, x, y):
        # Buscar si se clickeó un nodo existente
        clicked_node_id = self._find_node_at(x, y)

        if clicked_node_id is None:
            return  # Click en el vacío ignora

        if self.edge_start_node is None:
            # Primer click (Origen)
            self.edge_start_node = clicked_node_id
            self.lbl_status.config(text=f"Conectando: {clicked_node_id} -> ??? (Click Nodo B)")
            # Feedback visual (Círculo amarillo)
            n = self.network.nodes[clicked_node_id]
            self.canvas.create_oval(n.x - 8, n.y - 8, n.x + 8, n.y + 8, outline="yellow", width=3, tags="temp_ui")
        else:
            # Segundo click (Destino)
            start_id = self.edge_start_node
            end_id = clicked_node_id

            if start_id == end_id:
                return  # No auto-ciclos

            # Pedir datos de la vía
            speed = simpledialog.askfloat("Nueva Vía", "Velocidad Máx (km/h):", initialvalue=80.0)
            if speed:
                # Crear vía BIDIRECCIONAL para permitir retorno
                self.network.add_edge(start_id, end_id, max_speed=speed, gradient=0.0)
                self.network.add_edge(end_id, start_id, max_speed=speed, gradient=0.0)
                print(f"Vía creada: {start_id} <-> {end_id}")

            # Resetear
            self.edge_start_node = None
            self.canvas.delete("temp_ui")
            self.lbl_status.config(text="Modo: CONECTAR (Click Nodo A)")
            self._draw_network_static()

    def _find_node_at(self, x, y, radius=15):
        """Busca si hay un nodo cerca de las coordenadas."""
        for n in self.network.nodes.values():
            if abs(n.x - x) < radius and abs(n.y - y) < radius:
                return n.id
        return None

    def spawn_custom_train(self):
        """Despacha un tren con una ruta definida por el usuario."""
        route_str = simpledialog.askstring("Despachar Tren", "Secuencia de Nodos (ej: 1,2,3,1):")

        if not route_str: return

        try:
            # Convertir "1, 2, 3" -> [1, 2, 3]
            route_nodes = [int(s.strip()) for s in route_str.split(',')]

            # Validaciones básicas
            if len(route_nodes) < 2:
                messagebox.showerror("Error", "La ruta debe tener al menos 2 nodos.")
                return

            # Verificar conectividad básica (existencia de nodos)
            for nid in route_nodes:
                if nid not in self.network.nodes:
                    messagebox.showerror("Error", f"El nodo {nid} no existe.")
                    return

            # Crear Tren
            train_id = f"T{len(self.trains) + 1}"
            new_train = TrainAgent(train_id, self.network, self.canvas, route_nodes)
            self.trains.append(new_train)
            print(f"Tren {train_id} despachado en ruta {route_nodes}")

        except ValueError:
            messagebox.showerror("Error", "Formato inválido. Use números separados por coma.")
        except Exception as e:
            messagebox.showerror("Error crítico", str(e))

    def _select_train_interaction(self, x, y):
        # Lógica original de selección
        item = self.canvas.find_closest(x, y)
        tags = self.canvas.gettags(item)
        train_tag = next((t for t in tags if t.startswith("train_")), None)

        if train_tag:
            t_id = train_tag.split("_")[1]
            for train in self.trains:
                if train.id == t_id:
                    self.selected_train = train
                    self.lbl_train_id.config(text=f"Inspector: Tren {t_id}")
                    self.update_inspector(train)
                    break

    # --- SIMULACIÓN Y RENDERIZADO (Igual que antes) ---
    def toggle_simulation(self):
        self.is_running = not self.is_running
        if self.is_running:
            self.run_loop()

    def run_loop(self):
        if not self.is_running: return
        for train in self.trains:
            train.update(self.dt)
        if self.selected_train:
            self.update_inspector(self.selected_train)
        self.root.after(self.refresh_rate, self.run_loop)

    def _setup_demo_network(self):
        # Misma red demo bidireccional que arreglamos antes
        self.network.add_node(1, 100, 300, "Station")
        self.network.add_node(2, 300, 100, "Switch")
        self.network.add_node(3, 700, 100, "Switch")
        self.network.add_node(4, 900, 300, "Station")
        self.network.add_node(5, 700, 500, "Switch")
        self.network.add_node(6, 300, 500, "Switch")

        def add_bi(u, v, s, g):
            self.network.add_edge(u, v, s, g)
            self.network.add_edge(v, u, s, -g)

        add_bi(1, 2, 60, 2.0)
        add_bi(2, 3, 100, 0.0)
        add_bi(3, 4, 60, -2.0)
        add_bi(4, 5, 60, 0.0)
        add_bi(5, 6, 100, 0.0)
        add_bi(6, 1, 50, 0.0)

    def _draw_network_static(self):
        self.canvas.delete("static_layer")
        # Vías
        for edge in self.network.edges:
            n1 = self.network.nodes[edge.source_id]
            n2 = self.network.nodes[edge.target_id]
            # Dibujamos flechas pequeñas para indicar dirección si estamos en modo edición
            self.canvas.create_line(n1.x, n1.y, n2.x, n2.y, width=2, fill="#505050", tags="static_layer")

        # Nodos
        for node in self.network.nodes.values():
            color = "white" if node.type == "Station" else "gray"
            sz = 10 if node.type == "Station" else 6
            self.canvas.create_oval(node.x - sz, node.y - sz, node.x + sz, node.y + sz, fill=color, outline="black",
                                    tags="static_layer")
            self.canvas.create_text(node.x, node.y + 18, text=str(node.id), fill="white", font=("Arial", 8),
                                    tags="static_layer")

    def update_inspector(self, train: TrainAgent):
        # (Mismo código de inspector visual que definimos en la respuesta anterior)
        # Copia aquí el método update_inspector corregido que muestra el TEXTO de las reglas.
        # Por brevedad, asumo que usas la versión que te di que lee train.brain.rules_source

        telemetry = f"""
        Velocity: {train.velocity:.1f} km/h
        Throttle: {train.current_cmd:.1f} %
        Next Dist: {train.network.get_edge_data(train.current_edge.source_id, train.current_edge.target_id).length - train.position_on_edge:.1f} m
        Gradient: {train.current_edge.gradient:.1f} %
        """
        self.lbl_telemetry.config(text=telemetry)
        self.rule_canvas.delete("all")
        rules_data = train.get_fuzzy_status()
        if not rules_data: return

        rules_text = train.brain.rules_source
        y_offset = 10
        for i, strength in enumerate(rules_data):
            if strength > 0.01:
                bar_width = strength * 50
                color = "green" if strength > 0.6 else "orange"
                if strength < 0.2: color = "red"
                self.rule_canvas.create_rectangle(10, y_offset, 10 + bar_width, y_offset + 15, fill=color)
                self.rule_canvas.create_text(10 + bar_width + 15, y_offset + 8, text=f"{strength:.2f}",
                                             font=("Arial", 8, "bold"))

                raw_text = rules_text[i] if i < len(rules_text) else f"Rule {i + 1}"
                clean_text = raw_text.replace("IF ", "").replace("THEN ", "=> ").replace("(", "").replace(")", "")
                self.rule_canvas.create_text(10, y_offset + 20, text=clean_text, anchor="w", font=("Arial", 7),
                                             fill="#333333")
                y_offset += 35


if __name__ == "__main__":
    root = tk.Tk()
    app = RailwayGUI(root)
    root.mainloop()