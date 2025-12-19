from simpful import *


class FuzzyBrain:
    def __init__(self):
        self.fs_longitudinal = FuzzySystem()
        self.rules_source = []
        self._build_longitudinal_system()

        self.fs_lateral = FuzzySystem()
        self._build_lateral_system()

    def _build_longitudinal_system(self):
        # --- VARIABLES ---

        # ERROR: Ajuste fino para detectar pequeños desvíos
        s_ng = TriangleFuzzySet(-30, -30, -15, term="NG")
        s_np = TriangleFuzzySet(-20, -10, -2, term="NP")  # NP llega hasta -2
        # ZE ahora es muy estrecho para forzar acción si hay mínimo error
        s_ze = TriangleFuzzySet(-3, 0, 3, term="ZE")
        s_pp = TriangleFuzzySet(2, 10, 20, term="PP")  # PP empieza en 2
        s_pg = TriangleFuzzySet(15, 30, 30, term="PG")
        self.fs_longitudinal.add_linguistic_variable("Error", LinguisticVariable([s_ng, s_np, s_ze, s_pp, s_pg],
                                                                                 universe_of_discourse=[-30, 30]))

        # DISTANCIA
        s_c = TrapezoidFuzzySet(0, 0, 150, 300, term="C")
        s_m = TrapezoidFuzzySet(200, 400, 700, 900, term="M")
        s_l = TrapezoidFuzzySet(800, 1000, 2000, 2000, term="L")
        self.fs_longitudinal.add_linguistic_variable("Dist", LinguisticVariable([s_c, s_m, s_l],
                                                                                universe_of_discourse=[0, 2000]))

        # PENDIENTE
        s_nb = TriangleFuzzySet(-5, -5, -1, term="NB")
        s_ze = TriangleFuzzySet(-2, 0, 2, term="ZE")
        s_pb = TriangleFuzzySet(1, 5, 5, term="PB")
        self.fs_longitudinal.add_linguistic_variable("Grad", LinguisticVariable([s_nb, s_ze, s_pb],
                                                                                universe_of_discourse=[-5, 5]))

        # ACCIÓN
        s_fn = TriangleFuzzySet(-100, -100, -60, term="FN")
        s_nm = TriangleFuzzySet(-70, -40, -10, term="NM")
        s_nc = TriangleFuzzySet(-15, 0, 15, term="NC")
        s_pa = TriangleFuzzySet(10, 40, 70, term="PA")
        s_fp = TriangleFuzzySet(60, 100, 100, term="FP")
        self.fs_longitudinal.add_linguistic_variable("Power", LinguisticVariable([s_fn, s_nm, s_nc, s_pa, s_fp],
                                                                                 universe_of_discourse=[-100, 100]))

        # --- MATRIZ DE REGLAS (NotebookLM Base + Ajustes de Arranque) ---
        self.rules_source = [
            # 1. ERROR MUY GRANDE (PG) -> ACELERAR
            "IF (Error IS PG) THEN (Power IS FP)",

            # 2. ERROR PEQUEÑO (PP) -> Acelerar suave
            # Ajuste: Si es bajada (NB) y estamos cerca, usar PA (Acelerar suave) en vez de NC,
            # para vencer la fricción estática si estamos parados.
            "IF (Error IS PP) AND (Dist IS C) AND (Grad IS NB) THEN (Power IS PA)",
            "IF (Error IS PP) AND (Dist IS C) AND (Grad IS PB) THEN (Power IS FP)",
            "IF (Error IS PP) AND (Dist IS C) AND (Grad IS ZE) THEN (Power IS PA)",
            "IF (Error IS PP) AND (Dist IS M) THEN (Power IS PA)",
            "IF (Error IS PP) AND (Dist IS L) THEN (Power IS PA)",

            # 3. VELOCIDAD CORRECTA (ZE) -> Mantener
            "IF (Error IS ZE) AND (Dist IS C) AND (Grad IS NB) THEN (Power IS NM)",
            "IF (Error IS ZE) AND (Dist IS C) AND (Grad IS PB) THEN (Power IS PA)",
            "IF (Error IS ZE) AND (Dist IS C) AND (Grad IS ZE) THEN (Power IS NC)",
            "IF (Error IS ZE) AND (Dist IS M) THEN (Power IS NC)",
            "IF (Error IS ZE) AND (Dist IS L) THEN (Power IS NC)",

            # 4. RÁPIDO (NP) -> Frenar suave
            "IF (Error IS NP) AND (Dist IS C) THEN (Power IS NM)",
            "IF (Error IS NP) AND (Dist IS M) THEN (Power IS NC)",
            "IF (Error IS NP) AND (Dist IS L) THEN (Power IS NC)",
            "IF (Error IS NP) AND (Dist IS L) AND (Grad IS NB) THEN (Power IS NM)",

            # 5. MUY RÁPIDO (NG) -> Freno total
            "IF (Error IS NG) THEN (Power IS FN)"
        ]

        self.fs_longitudinal.add_rules(self.rules_source)

    # ... (Resto de métodos lateral, compute_throttle, get_explanations igual que antes) ...
    def _build_lateral_system(self):
        s_free = TriangleFuzzySet(0, 0, 30, term="Free")
        s_mod = TriangleFuzzySet(20, 50, 80, term="Mod")
        s_jam = TriangleFuzzySet(70, 100, 100, term="Jam")
        self.fs_lateral.add_linguistic_variable("Congestion", LinguisticVariable([s_free, s_mod, s_jam],
                                                                                 universe_of_discourse=[0, 100]))

        s_avoid = TriangleFuzzySet(0, 0, 3, term="Avoid")
        s_ok = TriangleFuzzySet(3, 5, 7, term="Ok")
        s_pref = TriangleFuzzySet(7, 10, 10, term="Pref")
        self.fs_lateral.add_linguistic_variable("Desire", LinguisticVariable([s_avoid, s_ok, s_pref],
                                                                             universe_of_discourse=[0, 10]))

        rules = [
            "IF (Congestion IS Free) THEN (Desire IS Pref)",
            "IF (Congestion IS Jam) THEN (Desire IS Avoid)",
            "IF (Congestion IS Mod) THEN (Desire IS Ok)"
        ]
        self.fs_lateral.add_rules(rules)

    def compute_throttle(self, distance: float, current_speed: float, target_speed: float, gradient: float) -> float:
        velocity_error = target_speed - current_speed

        dist_input = max(0, min(2000, distance))
        err_input = max(-30, min(30, velocity_error))
        grad_input = max(-5, min(5, gradient))

        self.fs_longitudinal.set_variable("Dist", dist_input)
        self.fs_longitudinal.set_variable("Error", err_input)
        self.fs_longitudinal.set_variable("Grad", grad_input)

        try:
            result = self.fs_longitudinal.Mamdani_inference(["Power"])
            return result["Power"]
        except:
            return 0.0

    def get_explanations(self, distance: float = None, error: float = None, gradient: float = None):
        if distance is not None:
            self.fs_longitudinal.set_variable("Dist", max(0, min(2000, distance)))
            self.fs_longitudinal.set_variable("Error", max(-30, min(30, error)))
            self.fs_longitudinal.set_variable("Grad", max(-5, min(5, gradient)))
        try:
            return self.fs_longitudinal.get_firing_strengths()
        except:
            return []