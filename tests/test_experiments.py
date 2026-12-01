import tempfile
import unittest
from pathlib import Path

from p2p_search.charts import generate_charts
from p2p_search.experiments import run_experiments


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class ExperimentTests(unittest.TestCase):
    def test_experiment_creates_csvs_and_three_charts(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            summaries, details = run_experiments(
                [PROJECT_ROOT / "cenarios" / "anel_12_atalhos.json"],
                ttl=6,
                repetitions=1,
                output_directory=output,
            )
            charts = generate_charts(summaries, output / "graficos")

            self.assertEqual(len(summaries), 4)
            self.assertTrue(details)
            self.assertTrue((output / "resumo.csv").is_file())
            self.assertTrue((output / "resultados_detalhados.csv").is_file())
            self.assertEqual(len(charts), 3)
            self.assertTrue(all(path.is_file() for path in charts))


if __name__ == "__main__":
    unittest.main()
