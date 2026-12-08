# Heterogeneous Network Simulation for Return-Visit-Aware FANET Routing

A modular simulation environment for autonomous flying ad hoc networks (FANETs) with pluggable routing algorithms and support for both simulated and real-world UAV hardware.

## 🎯 Overview

This project provides a flexible simulation framework for studying heterogeneous UAV networks. It separates the core simulation engine from algorithm implementations, allowing easy development and testing of new routing strategies. The architecture supports both simulated environments and real drone hardware (DJI Tello, CoDrone).

## ✨ Features

- **Modular Architecture**: Clean separation between core simulation engine, domain models, and algorithms
- **Pluggable Algorithms**: Easy to implement and test new routing algorithms
- **Multi-UAV Support**: Simulate heterogeneous networks with different drone types
- **Real Hardware Integration**: Support for DJI Tello and CoDrone drones
- **Graphical User Interface**: Interactive simulation visualization and control
- **Comprehensive Testing**: Unit tests for core functionality
- **Publication-Ready**: Cite in your research using provided CITATION files

## 📁 Project Structure

```
├── simulation_core/        # Engine, walls, wind zones, shared world generator (worlds.py), API, registry
├── simulation_app/         # Domain entities, GUI, hardware integrations
├── algorithms/             # DQN agent (reinforcementagent.py, model.py), Greedy, Connectivity-aware
├── experiments/            # Condition grid, episode runner, recording, iterative trainer, statistics
├── tools/replay.py         # Replays any recorded episode exactly from its decision log
├── train.py                # Iterative global-DQN training (resumable)
├── benchmark.py            # Common-world benchmark over the full condition grid
├── tablolar.py             # Per-condition and combined result tables
├── tests/                  # Unit tests
└── docs/                   # MIMARI_V2.md (design decisions), KOD_DOKUMANTASYONU.md (code documentation)
```

## 🔬 Experiments (architecture v2)

Full description: [docs/MIMARI_V2.md](docs/MIMARI_V2.md) and [docs/KOD_DOKUMANTASYONU.md](docs/KOD_DOKUMANTASYONU.md).

```bash
python train.py --name ana_s0 --seed 0      # train (≤10 iterations per run; rerun the same command to continue)
python train.py --name ana_s1 --seed 1      # same experiment, other training seed (≥3 seeds for papers)
python train.py --name ana_s2 --seed 2
python benchmark.py --run runs/ana_s0 runs/ana_s1 runs/ana_s2 --out results/bench_ana   # unseen common worlds
python tablolar.py results/bench_ana        # rebuild tables
python tools/replay.py --run runs/ana_s0 --iteration 12 \
    --condition duvarli_ruzgarli/ziyaret_coklu/ground_var/esik_200/drone_05/hedef_010 --episode 3
```

- One global DQN for all 2880 conditions (4 environments × single/multi visit × no ground/ground × thresholds 50/100/200/500 × 2/3/5/10/20 drones × 1–100 goals).
- Multi visit: every goal must be visited 3 times with a 100-step cooldown (step clock, deterministic). Ground: a fixed station at the swarm centre is part of the network; goals lie within 0.8 × drones × threshold of it.
- The network sees every goal and every drone individually (Deep Sets: shared MLP + mean/max pooling, no attention); every free goal is a leader candidate.
- Fair, per-episode time limit: ⌈2.5 × reference⌉ + 200 steps, where the reference is a single virtual drone's nearest-goal tour; identical for every algorithm in the same episode (MIMARI_V2 §5).
- Training budget per condition = β × its typical time limit (≈3 h per iteration); β and the global update count are measured once and frozen in `config.json`, so training is bit-reproducible on the same software/hardware (MIMARI_V2 §4).
- Every drone decides every step; "keep" is always available; changing a decision costs −0.02 (switch component).
- Reward components (decomposed Q heads): visit +1, success +5, disconnect −(2 + remaining + 5), step −0.002, switch −0.02.
- Training and benchmark worlds come from disjoint seed spaces; within each, all conditions and algorithms share the same worlds (prefix design), verified with SHA-256 fingerprints.

## 🚀 Installation

### Prerequisites

- Python 3.11 or higher
- pip or conda package manager

### Basic Installation

```bash
# Clone the repository
git clone https://github.com/ErcanErkalkan/Simulation.git
cd Simulation

# Install in development mode
pip install -e .
```

### With Optional Hardware Support

```bash
# With CoDrone support
pip install -e ".[codrone]"

# With DJI Tello support
pip install -e ".[tello]"

# With all optional dependencies
pip install -e ".[codrone,tello]"
```

## 📖 Usage

### Running the Graphical User Interface

```bash
# Method 1: Direct execution
python ground_main.py

# Method 2: Using installed command (after pip install -e .)
simulation-ui
```

### Running Simulations Programmatically

```python
from simulation_core import SimulationEngine, SimulationConfig, AlgorithmRegistry
from algorithms import GreedyAlgorithm

# Create configuration
config = SimulationConfig(
    area_width=1000,
    area_height=1000,
    num_uavs=5,
    num_goals=10,
    uav_speed=2.0
)

# Initialize engine and register algorithm
registry = AlgorithmRegistry()
registry.register("greedy", GreedyAlgorithm)

engine = SimulationEngine(config, algorithm="greedy")

# Run simulation
for step in range(100):
    engine.step()
    print(f"Step {step}: {engine.get_statistics()}")
```

### Running Tests

```bash
# Run all tests
python -m unittest -v

# Run specific test module
python -m unittest tests.test_simulation -v

# Run with pytest (if installed)
pytest tests/ -v
```

## 🎮 UI Controls

- **Condition & world panel**: choose environment, visit mode, ground, threshold, drone and goal counts, train/benchmark world and index; "Dünyayı Yükle" loads it with the same generator used by training and benchmark.
- **Modeli İzle**: runs the latest global model of a training run (`runs/<name>`) on the loaded world with ε = 0.
- **Yapay Zeka Eğit**: starts `train.py --name <name>` as a subprocess (same code as the terminal); the stop button interrupts it safely.
- **Algorithm Selection**, **Speed**, **Threshold**, **Hardware Mode** (Tello / CoDrone) as before.

## 🧪 Testing

The project includes comprehensive unit tests covering:

- Core simulation engine functionality
- Algorithm implementations
- Domain entity operations
- Configuration management

Run tests with:

```bash
python -m unittest discover -s tests -t . -v
```

## 📚 Extending the Framework

### Creating a Custom Algorithm

1. Create a new file in `user_algorithms/`:

```python
from simulation_core import SimulationAlgorithm, AlgorithmPlan

class MyCustomAlgorithm(SimulationAlgorithm):
    """Custom routing algorithm."""
    
    def get_plan(self, context):
        """Generate allocation plan for current simulation state."""
        # Implement your algorithm logic here
        plan = AlgorithmPlan()
        # ... populate plan ...
        return plan
```

2. Register and use it in the simulation

3. See `user_algorithms/example_user_algorithm.py` for a complete example

## 📰 Citation

If you use this simulation framework in your research, please cite:

```bibtex
@article{erkalkan2024returnvisit,
  title   = {Addressing the Return Visit Challenge in Autonomous Flying Ad Hoc Networks Linked to a Central Station},
  author  = {Erkalkan, Ercan and Topuz, Vedat and Buldu, Ali},
  journal = {Sensors},
  volume  = {24},
  number  = {23},
  pages   = {7859},
  year    = {2024},
  doi     = {10.3390/s24237859}
}
```

## 📋 Requirements

### Core Dependencies
- numpy >= 1.26
- scipy >= 1.11

### Optional Dependencies
- codrone-edu >= 2.0 (for CoDrone hardware support)
- djitellopy >= 2.5.0 and opencv-python >= 4.8.0 (for DJI Tello support)

See `requirements.txt` for full dependency list.

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🤝 Contributing

Contributions are welcome! To contribute:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## 👨‍💼 Author

**Ercan Erkalkan**

- GitHub: [@ErcanErkalkan](https://github.com/ErcanErkalkan)
- Research: Autonomous Flying Networks, UAV Routing

## 📚 Related Publications

- Erkalkan, E., Topuz, V., & Buldu, A. (2024). "Addressing the Return Visit Challenge in Autonomous Flying Ad Hoc Networks Linked to a Central Station." *Sensors*, 24(23), 7859.

## 🙏 Acknowledgments

This research was conducted as part of PhD studies in Computer Engineering at [University Name].

## 📞 Support

For questions, issues, or suggestions:
- Open an issue on GitHub
- Contact the author directly

---

**Last Updated**: 2026-05-03
**Version**: 0.1.0
