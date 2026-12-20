import csv
import tempfile
import unittest
from pathlib import Path

from Q2014_ZL import (
    build_figure, export_csv, format_chart_title, parse_display_ranges, parse_y_ranges,
    read_tlog, select_last_points,
)


class ChartTitleTests(unittest.TestCase):
    def test_title_includes_filename_and_optional_custom_text(self):
        path = Path('logs') / 'sample.tlog'
        self.assertEqual(format_chart_title(path, '  Test run  '), 'sample.tlog - Test run')
        self.assertEqual(format_chart_title(path, '  '), 'sample.tlog')


class CapacitorSignalTests(unittest.TestCase):
    def test_parse_plot_and_export_capacitor_percentages(self):
        fields = ['0'] * 33
        fields[:4] = ['HF', 'PS1', '123,000', 'ON']
        fields[11] = '30'
        fields[16:20] = ['10,20', '12.5', '30,40', '67.8']
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / 'sample.txt'
            path.write_text(' '.join(fields) + '\n', encoding='utf-8')
            rows = read_tlog(path)
            self.assertEqual((rows[0]['C1'], rows[0]['C2']), (12.5, 67.8))
            fig = build_figure(rows, rows, ['C1', 'C2'], 'Test')
            self.assertEqual([ax.get_ylabel() for ax in fig.axes], ['C1 (%)', 'C2 (%)'])
            self.assertEqual([ax.collections[0].get_offsets()[0, 1] for ax in fig.axes], [12.5, 67.8])
            csv_path = Path(temp_dir) / 'selected.csv'
            export_csv(csv_path, rows)
            with csv_path.open(encoding='utf-8-sig', newline='') as csv_file:
                exported = next(csv.DictReader(csv_file))
            self.assertEqual((exported['C1'], exported['C2']), ('12.5', '67.8'))


class DisplayRangeTests(unittest.TestCase):
    def test_blank_ranges_show_full_chart(self):
        self.assertEqual(parse_display_ranges([('', ''), (' ', '')]), [])

    def test_up_to_three_ranges(self):
        self.assertEqual(
            parse_display_ranges([('0', '1.5'), ('2', '3'), ('4', '5')]),
            [(0, 1.5), (2, 3), (4, 5)],
        )

    def test_invalid_ranges(self):
        for pair in [('1', ''), ('x', '2'), ('-1', '2'), ('2', '2'),
                     ('3', '2'), ('nan', '2'), ('0', 'inf')]:
            with self.subTest(pair=pair), self.assertRaises(ValueError):
                parse_display_ranges([pair])

    def test_ranges_only_change_chart_view(self):
        rows = [
            {'time_s': 100, 'Pfwd': 30, 'RL': 10},
            {'time_s': 160, 'Pfwd': 30, 'RL': 20},
            {'time_s': 220, 'Pfwd': 30, 'RL': 30},
            {'time_s': 280, 'Pfwd': 30, 'RL': 40},
        ]
        selected = select_last_points(rows)
        original = [row.copy() for row in rows]
        fig = build_figure(rows, selected, ['Pfwd', 'RL'], 'Test',
                           [(0, 1), (1, 2), (2, 3)])
        self.assertEqual(len(fig.axes), 6)
        for row in range(2):
            for col in range(3):
                ax = fig.axes[row * 3 + col]
                self.assertEqual(ax.get_xlim(), (col, col + 1))
                self.assertEqual(len(ax.collections[0].get_offsets()), len(selected))
        self.assertEqual(rows, original)
        self.assertEqual(selected, rows[:3])

    def test_default_chart_retains_one_column(self):
        rows = [{'time_s': 100, 'Pfwd': 30}, {'time_s': 160, 'Pfwd': 40}]
        fig = build_figure(rows, rows, ['Pfwd'], 'Test')
        self.assertEqual(len(fig.axes), 1)
        self.assertLess(fig.axes[0].get_xlim()[0], 0)
        self.assertGreater(fig.axes[0].get_xlim()[1], 1)


class YRangeTests(unittest.TestCase):
    def test_optional_per_signal_limits(self):
        self.assertEqual(
            parse_y_ranges({'Pfwd': (' ', ''), 'RL': (' -10 ', '2.5')}),
            {'RL': (-10, 2.5)},
        )

    def test_invalid_limits(self):
        for pair in [('1', ''), ('', '1'), ('x', '2'), ('2', '2'),
                     ('3', '2'), ('nan', '2'), ('0', 'inf')]:
            with self.subTest(pair=pair), self.assertRaisesRegex(ValueError, 'RL'):
                parse_y_ranges({'RL': pair})

    def test_limits_apply_per_signal_across_time_ranges(self):
        rows = [
            {'time_s': 100, 'Pfwd': 30, 'RL': -20, 'XL': 5},
            {'time_s': 160, 'Pfwd': 40, 'RL': 20, 'XL': 15},
        ]
        fig = build_figure(rows, rows, ['Pfwd', 'RL', 'XL'], 'Test',
                           [(0, 1), (1, 2)], {'Pfwd': (0, 50), 'RL': (-10, 10)})
        self.assertEqual([ax.get_ylim() for ax in fig.axes[:4]],
                         [(0, 50), (0, 50), (-10, 10), (-10, 10)])
        self.assertLess(fig.axes[4].get_ylim()[0], 5)
        self.assertGreater(fig.axes[4].get_ylim()[1], 15)
        self.assertEqual(fig.axes[4].get_ylim(), fig.axes[5].get_ylim())
        self.assertEqual(rows[0]['RL'], -20)


if __name__ == '__main__':
    unittest.main()
