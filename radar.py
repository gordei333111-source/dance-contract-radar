<!DOCTYPE html>
<html lang="ru" data-theme="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="theme-color" content="#000000" />
  <title>Dance Contract Radar</title>
  <style>
    :root, [data-theme="dark"] {
      --bg: #000000;
      --elevated: #1C1C1E;
      --elevated-2: #2C2C2E;
      --glass: rgba(28, 28, 30, 0.82);
      --glass-border: rgba(255, 255, 255, 0.14);
      --hairline: rgba(255, 255, 255, 0.09);
      --label: #FFFFFF;
      --secondary: rgba(235, 235, 245, 0.68);
      --tertiary: rgba(235, 235, 245, 0.42);
      --accent: #0A84FF;
      --accent-soft: rgba(10, 132, 255, 0.18);
      --green: #30D158;
      --green-soft: rgba(48, 209, 88, 0.16);
      --amber: #FF9F0A;
      --amber-soft: rgba(255, 159, 10, 0.16);
      --red: #FF453A;
      --red-soft: rgba(255, 69, 58, 0.16);
      --shadow: 0 10px 30px rgba(0, 0, 0, 0.45);
    }

    [data-theme="light"] {
      --bg: #F2F2F7;
      --elevated: #FFFFFF;
      --elevated-2: #F2F2F7;
      --glass: rgba(255, 255, 255, 0.86);
      --glass-border: rgba(60, 60, 67, 0.16);
      --hairline: rgba(60, 60, 67, 0.12);
      --label: #000000;
      --secondary: rgba(60, 60, 67, 0.72);
      --tertiary: rgba(60, 60, 67, 0.48);
      --accent: #007AFF;
      --accent-soft: rgba(0, 122, 255, 0.12);
      --green: #248A3D;
      --green-soft: rgba(36, 138, 61, 0.12);
      --amber: #C93400;
      --amber-soft: rgba(255, 149, 0, 0.14);
      --red: #D70015;
      --red-soft: rgba(255, 59, 48, 0.12);
      --shadow: 0 8px 24px rgba(0, 0, 0, 0.06);
    }

    * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
    html { scroll-behavior: smooth; }
    body {
      margin: 0;
      background: var(--bg);
      color: var(--label);
      font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "Inter", system-ui, sans-serif;
      line-height: 1.45;
      -webkit-font-smoothing: antialiased;
      transition: background-color 0.2s ease, color 0.2s ease;
    }

    .num { font-variant-numeric: tabular-nums; }

    header {
      position: sticky;
      top: 0;
      z-index: 30;
      background: var(--glass);
      backdrop-filter: saturate(180%) blur(24px);
      -webkit-backdrop-filter: saturate(180%) blur(24px);
      border-bottom: 1px solid var(--hairline);
      padding: 12px 18px;
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
      justify-content: space-between;
    }

    .brand-title { font-size: 1.2rem; font-weight: 700; letter-spacing: -0.02em; margin: 0; }
    .meta-bar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; font-size: 0.8rem; color: var(--secondary); }

    button, select, input {
      min-height: 38px;
      border-radius: 11px;
      border: 1px solid var(--glass-border);
      background: var(--elevated-2);
      color: var(--label);
      padding: 0 12px;
      font-size: 0.84rem;
      font-family: inherit;
      transition: background-color 0.16s ease, border-color 0.16s ease, transform 0.12s ease;
    }

    button { font-weight: 600; cursor: pointer; display: inline-flex; align-items: center; justify-content: center; gap: 6px; }
    button:active { transform: scale(0.98); }
    button:hover, select:hover, input:focus { border-color: var(--accent); outline: none; }

    .btn-primary { background: var(--accent); color: #FFFFFF; border-color: var(--accent); }
    .btn-toggle.active { background: var(--accent-soft); color: var(--accent); border-color: var(--accent); }

    .agency-banner {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      background: var(--accent-soft);
      border: 1px solid var(--accent);
      border-radius: 12px;
      padding: 8px 12px;
    }
    .agency-name-highlight {
      font-size: 0.96rem;
      font-weight: 700;
      color: var(--accent);
      letter-spacing: -0.01em;
    }

    .container { max-width: 1380px; margin: 0 auto; padding: 14px 18px 92px; }

    .presets { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 10px; margin-bottom: 10px; scrollbar-width: none; }
    .presets::-webkit-scrollbar { display: none; }
    .preset-chip { white-space: nowrap; flex-shrink: 0; border-radius: 999px; min-height: 34px; padding: 0 14px; font-size: 0.8rem; background: var(--elevated); }
    .preset-chip.active { background: var(--accent); color: #FFFFFF; border-color: var(--accent); }

    .nav-strip {
      display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px;
      align-items: center; justify-content: space-between;
      background: var(--elevated); border: 1px solid var(--hairline);
      border-radius: 14px; padding: 8px 10px; box-shadow: var(--shadow);
    }
    .nav-group { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
    .nav-btn { background: transparent; border-color: transparent; color: var(--secondary); }
    .nav-btn.active { background: var(--accent-soft); color: var(--accent); }

    .filters-panel {
      background: var(--elevated); border: 1px solid var(--hairline);
      border-radius: 18px; padding: 14px; margin-bottom: 12px;
      display: grid; grid-template-columns: repeat(auto-fill, minmax(195px, 1fr));
      gap: 12px; box-shadow: var(--shadow);
    }

    .field { display: flex; flex-direction: column; gap: 5px; font-size: 0.74rem; font-weight: 500; color: var(--secondary); }
    .field input[type="range"] { padding: 0; min-height: 32px; background: transparent; border: none; accent-color: var(--accent); }

    .multi-genres {
      display: flex; flex-wrap: wrap; gap: 5px; max-height: 78px; overflow-y: auto;
      background: var(--elevated-2); border: 1px solid var(--glass-border); border-radius: 10px; padding: 6px;
    }
    .genre-pill {
      display: inline-flex; align-items: center; gap: 5px; font-size: 0.74rem;
      color: var(--label); padding: 3px 8px; border-radius: 7px; background: var(--elevated); cursor: pointer;
    }
    .genre-pill input { min-height: auto; width: auto; margin: 0; padding: 0; accent-color: var(--accent); }

    .active-filters-bar { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 12px; align-items: center; }
    .active-chip {
      display: inline-flex; align-items: center; gap: 6px; font-size: 0.75rem; min-height: 28px;
      padding: 0 11px; background: var(--accent-soft); border: 1px solid transparent;
      color: var(--accent); border-radius: 999px; cursor: pointer;
    }

    .kpi-strip { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 10px; margin-bottom: 12px; }
    .kpi-box { background: var(--elevated); border: 1px solid var(--hairline); border-radius: 16px; padding: 12px 14px; box-shadow: var(--shadow); }
    .kpi-label { font-size: 0.74rem; color: var(--secondary); }
    .kpi-num { font-size: 1.3rem; font-weight: 700; margin-top: 4px; }

    .summary-line {
      font-size: 0.84rem; color: var(--secondary); margin-bottom: 12px;
      display: flex; flex-wrap: wrap; gap: 8px; align-items: center; justify-content: space-between;
    }

    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 14px; }

    .card {
      background: var(--elevated); border: 1px solid var(--hairline); border-radius: 20px;
      padding: 16px; display: flex; flex-direction: column; gap: 11px;
      box-shadow: var(--shadow); cursor: pointer; transition: transform 0.16s ease, border-color 0.16s ease;
    }
    .card:hover { transform: translateY(-2px); border-color: var(--accent); }
    .card.is-new { border-color: var(--accent); }

    .badges { display: flex; flex-wrap: wrap; gap: 6px; }
    .badge {
      font-size: 0.7rem; font-weight: 600; padding: 3px 9px; border-radius: 999px;
      background: var(--elevated-2); color: var(--secondary); border: 1px solid var(--hairline);
    }
    .badge.accent { background: var(--accent-soft); color: var(--accent); border-color: transparent; }
    .badge.ok { background: var(--green-soft); color: var(--green); border-color: transparent; }
    .badge.warn { background: var(--amber-soft); color: var(--amber); border-color: transparent; }
    .badge.err { background: var(--red-soft); color: var(--red); border-color: transparent; }

    .info-grid {
      display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px;
      background: var(--elevated-2); border-radius: 14px; padding: 10px 12px; font-size: 0.8rem;
    }
    .info-cell span { color: var(--tertiary); display: block; font-size: 0.69rem; margin-bottom: 2px; }

    .score-box {
      display: flex; justify-content: space-between; align-items: baseline;
      border-top: 1px solid var(--hairline); padding-top: 10px; gap: 10px;
    }
    .score-val { font-size: 1.18rem; font-weight: 700; color: var(--green
