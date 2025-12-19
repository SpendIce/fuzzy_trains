import time
import math
from fuzzy_brain import FuzzyBrain
from railway_network import RailwayNetwork


class PhysicsModel:
    def __init__(self, mass_tonnes: float = 50.0):
        self.mass = mass_tonnes * 1000.0
        self.g = 9.81
        self.effective_mass = self.mass * 1.05
        self.A = 1000.0
        self.B = 20.0
        self.C = 1.5
        self.max_tractive_force = 300000.0
        self.max_braking_force = 400000.0

    def calculate_forces(self, velocity: float, throttle_pct: float, gradient_pct: float) -> float:
        f_applied = 0.0
        if throttle_pct >= 0:
            f_applied = (throttle_pct / 100.0) * self.max_tractive_force
        else:
            f_applied = (throttle_pct / 100.0) * self.max_braking_force

        v_ms = velocity / 3.6
        sin_theta = gradient_pct / 100.0
        f_gravity = self.mass * self.g * sin_theta
        f_resistive = self.A + (self.B * v_ms) + (self.C * (v_ms ** 2))

        if v_ms > 0.01:
            f_net = f_applied - f_resistive - f_gravity
        else:
            static_resistance = self.A + f_gravity
            if f_applied > static_resistance:
                f_net = f_applied - static_resistance
            elif f_applied < -static_resistance:
                f_net = f_applied + static_resistance
            else:
                f_net = 0.0

        return f_net


class TrainAgent:
    def __init__(self, train_id: str, network: RailwayNetwork, canvas, route_nodes: list):
        self.id = train_id
        self.network = network
        self.canvas = canvas
        self.brain = FuzzyBrain()
        self.physics = PhysicsModel(mass_tonnes=50.0)

        self.route = route_nodes
        self.current_route_index = 0
        self.reversing = False

        self._setup_position()
        self._initialize_graphics()

        self.velocity = 0.0
        self.acceleration = 0.0
        self.current_cmd = 0.0

        self.is_waiting = False
        self.wait_start_time = 0.0
        self.stop_duration = 3.0

        self._last_fuzzy_inputs = (0, 0, 0)

    def _setup_position(self):
        """Ubica el tren en el tramo lógico actual."""
        if self.current_route_index >= len(self.route) - 1:
            return  # Seguridad para índice fuera de rango

        start = self.route[self.current_route_index]
        end = self.route[self.current_route_index + 1]

        self.current_edge = self.network.get_edge_data(start, end)

        if self.current_edge is None:
            print(f"CRITICAL ERROR: No track defined from Node {start} to Node {end}.")
            print("The train cannot reverse because the return track does not exist.")
            self.velocity = 0

        self.position_on_edge = 0.0

    def _initialize_graphics(self):
        node_obj = self.network.nodes[self.current_edge.source_id]
        self.rect_id = self.canvas.create_rectangle(
            node_obj.x - 10, node_obj.y - 5, node_obj.x + 10, node_obj.y + 5,
            fill="cyan", tags=f"train_{self.id}"
        )
        self.text_id = self.canvas.create_text(
            node_obj.x, node_obj.y - 15,
            text=f"{self.id}", font=("Arial", 8), tags=f"label_{self.id}"
        )

    def _calculate_target_speed(self, dist_to_node: float, speed_limit: float) -> float:
        braking_distance = 500.0
        min_approach_speed = 5.0

        if dist_to_node > braking_distance:
            return speed_limit
        elif dist_to_node <= 0.1:
            return 0.0
        else:
            factor = math.sqrt(dist_to_node / braking_distance)
            target = speed_limit * factor
            if target < min_approach_speed and dist_to_node > 2.0:
                return min_approach_speed
            return target

    def update(self, dt: float):
        # --- SAFEGUARD: Si no hay vía válida, no hacer nada ---
        if self.current_edge is None:
            return
        # 0. GESTIÓN DE ESPERA Y TRANSICIÓN
        if self.is_waiting:
            if time.time() - self.wait_start_time > self.stop_duration:
                self.is_waiting = False
                # CRUCIAL: Al terminar la espera, forzamos el avance lógico
                # para salir de la condición de llegada (<2.0m)
                self._advance_route()
                # Pequeño empuje para evitar inercia inicial
                self.velocity = 1.0
            else:
                self.velocity = 0.0
                self.current_cmd = -100
                return

        # 1. SENSE
        dist_to_node = self.current_edge.length - self.position_on_edge
        gradient = self.current_edge.gradient
        limit = self.current_edge.max_speed

        target_node = self.network.nodes[self.current_edge.target_id]
        is_station_stop = (target_node.type == "Station")

        # 2. THINK
        target_speed = limit

        if is_station_stop:
            target_speed = self._calculate_target_speed(dist_to_node, limit)

            # Lógica de Acople (Anti-Stall)
            if dist_to_node < 5.0 and self.velocity < 2.0:
                self.current_cmd = 15.0
            else:
                self.current_cmd = self.brain.compute_throttle(
                    distance=dist_to_node,
                    current_speed=self.velocity,
                    target_speed=target_speed,
                    gradient=gradient
                )

            # Condición de Llegada
            if dist_to_node < 2.0:
                self._handle_arrival()
                return
        else:
            # Paso por nodo
            self.current_cmd = self.brain.compute_throttle(dist_to_node, self.velocity, limit, gradient)

        self._last_fuzzy_inputs = (dist_to_node, target_speed - self.velocity, gradient)

        # 3. ACT
        f_net = self.physics.calculate_forces(self.velocity, self.current_cmd, gradient)
        self.acceleration = f_net / self.physics.effective_mass
        self.velocity += (self.acceleration * 3.6) * dt
        if self.velocity < 0: self.velocity = 0

        self.position_on_edge += (self.velocity / 3.6) * dt

        # Transición normal (para nodos que NO son estación)
        if self.position_on_edge >= self.current_edge.length:
            self._advance_route()

        # 4. DRAW
        self._update_graphics_position()

    def _handle_arrival(self):
        """Solo pausa el tren. La lógica de ruta se maneja al despertar."""
        print(f"Train {self.id} arrived at Node {self.current_edge.target_id}. Waiting...")
        self.is_waiting = True
        self.wait_start_time = time.time()
        self.velocity = 0.0

    def _advance_route(self):
        """Avanza lógica y físicamente al siguiente segmento."""
        # Verificar si llegamos al final de la ruta definida
        if self.current_route_index >= len(self.route) - 2:
            self._reverse_route()
        else:
            # Avanzar al siguiente tramo
            self.current_route_index += 1
            u = self.route[self.current_route_index]
            v = self.route[self.current_route_index + 1]

            next_edge = self.network.get_edge_data(u, v)
            if next_edge:
                self.current_edge = next_edge
                self.position_on_edge = 0.0  # Reiniciar posición en el nuevo tramo
                print(f"Train {self.id} advancing to segment {u}->{v}")
            else:
                # Error de topología
                self.velocity = 0
                print(f"Error: No edge between {u} and {v}")

    def _reverse_route(self):
        """Invierte la ruta y reinicia."""
        print(f"Train {self.id} reached end of line. Reversing...")
        self.route.reverse()
        self.current_route_index = 0
        self.reversing = not self.reversing
        self._setup_position()  # Reinicia edge y position_on_edge a 0

    def _update_graphics_position(self):
        n_start = self.network.nodes[self.current_edge.source_id]
        n_end = self.network.nodes[self.current_edge.target_id]
        len_edge = self.current_edge.length
        t = self.position_on_edge / len_edge if len_edge > 0 else 1.0

        cur_x = n_start.x + (n_end.x - n_start.x) * t
        cur_y = n_start.y + (n_end.y - n_start.y) * t

        self.canvas.coords(self.rect_id, cur_x - 10, cur_y - 5, cur_x + 10, cur_y + 5)
        self.canvas.coords(self.text_id, cur_x, cur_y - 15)

        status = "WAIT" if self.is_waiting else f"{self.velocity:.0f}"
        self.canvas.itemconfigure(self.text_id, text=f"{self.id} ({status})")

        if self.is_waiting:
            color = "orange"
        elif self.current_cmd > 10:
            color = "green"
        elif self.current_cmd < -10:
            color = "red"
        else:
            color = "cyan"
        self.canvas.itemconfigure(self.rect_id, fill=color)

    def get_fuzzy_status(self):
        d, e, g = self._last_fuzzy_inputs
        return self.brain.get_explanations(d, e, g)