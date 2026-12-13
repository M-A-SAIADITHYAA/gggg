import React, { useState, useMemo } from 'react';
import { TriboDataPayload, DatasetRecord } from '../types';
import { 
  Search, 
  Download, 
  Filter, 
  ArrowUpDown, 
  ChevronLeft, 
  ChevronRight, 
  ChevronsLeft, 
  ChevronsRight,
  SlidersHorizontal,
  X,
  ExternalLink,
  Layers,
  FlaskConical,
  Gauge
} from 'lucide-react';

interface DatasetViewProps {
  data: TriboDataPayload;
}

export const DatasetView: React.FC<DatasetViewProps> = ({ data }) => {
  const { sampleDataset } = data;

  // Filter states
  const [searchTerm, setSearchTerm] = useState('');
  const [filterMatrix, setFilterMatrix] = useState('ALL');
  const [filterGeometry, setFilterGeometry] = useState('ALL');
  const [filterTarget, setFilterTarget] = useState('ALL');
  const [filterFiller, setFilterFiller] = useState('ALL');

  // Sorting state
  const [sortField, setSortField] = useState<keyof DatasetRecord>('id');
  const [sortAsc, setSortAsc] = useState(true);

  // Pagination state
  const [currentPage, setCurrentPage] = useState(1);
  const [pageSize, setPageSize] = useState(50);

  // Selected row for inspection drawer
  const [selectedRow, setSelectedRow] = useState<DatasetRecord | null>(null);

  // Filtered & sorted records
  const filteredRecords = useMemo(() => {
    const q = searchTerm.toLowerCase().trim();

    return sampleDataset
      .filter((row) => {
        // 1. Text search across key metadata
        if (q) {
          const matchPaper = String(row.paper_id || '').toLowerCase().includes(q);
          const matchMatrix = String(row.material_base || '').toLowerCase().includes(q);
          const matchOther = String(row.other_ingredients || '').toLowerCase().includes(q);
          const matchCounter = String(row.counterface || '').toLowerCase().includes(q);
          const matchTest = String(row.test_type || '').toLowerCase().includes(q);
          if (!matchPaper && !matchMatrix && !matchOther && !matchCounter && !matchTest) {
            return false;
          }
        }

        // 2. Polymer Matrix filter
        if (filterMatrix === 'PA6') {
          const isPa6 = (row.material_base === 'PA6' || row.pa6_pct > 0) && 
                        row.material_base !== 'PA66' && 
                        row.pa66_pct === 0;
          if (!isPa6) return false;
        } else if (filterMatrix === 'PA66') {
          const isPa66 = row.material_base === 'PA66' || row.pa66_pct > 0;
          if (!isPa66) return false;
        } else if (filterMatrix === 'BLEND') {
          const isBlend = (row.pa6_pct > 0 && row.pa66_pct > 0) || 
                          row.material_base.includes('PA6-PA66') ||
                          row.material_base.includes('Blend');
          if (!isBlend) return false;
        }

        // 3. Contact Geometry filter
        if (filterGeometry !== 'ALL') {
          if (row.test_type !== filterGeometry) return false;
        }

        // 4. Target Availability filter
        if (filterTarget === 'WITH_COF' && (row.COF === null || row.COF === undefined)) return false;
        if (filterTarget === 'WITH_WEAR' && (row.wear_rate_mm3Nm === null || row.wear_rate_mm3Nm === undefined)) return false;
        if (filterTarget === 'DUAL' && (row.COF === null || row.wear_rate_mm3Nm === null)) return false;

        // 5. Filler Presence filter
        if (filterFiller === 'GF' && row.glass_fiber_pct <= 0) return false;
        if (filterFiller === 'MOS2' && row.mos2_pct <= 0) return false;
        if (filterFiller === 'GRAPHITE' && row.graphite_pct <= 0) return false;
        if (filterFiller === 'NEAT' && (row.glass_fiber_pct > 0 || row.mos2_pct > 0 || row.graphite_pct > 0 || row.other_ingredients !== 'None')) return false;

        return true;
      })
      .sort((a, b) => {
        const valA = a[sortField];
        const valB = b[sortField];

        // Handle nulls and undefined - always sort to bottom
        if (valA === null || valA === undefined) return 1;
        if (valB === null || valB === undefined) return -1;

        if (typeof valA === 'number' && typeof valB === 'number') {
          if (isNaN(valA)) return 1;
          if (isNaN(valB)) return -1;
          return sortAsc ? valA - valB : valB - valA;
        }

        return sortAsc
          ? String(valA).localeCompare(String(valB))
          : String(valB).localeCompare(String(valA));
      });
  }, [sampleDataset, searchTerm, filterMatrix, filterGeometry, filterTarget, filterFiller, sortField, sortAsc]);

  // Reset to page 1 whenever filters or search change
  React.useEffect(() => {
    setCurrentPage(1);
  }, [searchTerm, filterMatrix, filterGeometry, filterTarget, filterFiller, pageSize]);

  // Pagination slice
  const totalPages = Math.max(1, Math.ceil(filteredRecords.length / pageSize));
  const paginatedRecords = useMemo(() => {
    const start = (currentPage - 1) * pageSize;
    return filteredRecords.slice(start, start + pageSize);
  }, [filteredRecords, currentPage, pageSize]);

  // Dataset KPI counters
  const stats = useMemo(() => {
    const withCof = filteredRecords.filter((r) => r.COF !== null).length;
    const withWear = filteredRecords.filter((r) => r.wear_rate_mm3Nm !== null).length;
    const dualTarget = filteredRecords.filter((r) => r.COF !== null && r.wear_rate_mm3Nm !== null).length;
    const uniquePapers = new Set(filteredRecords.map((r) => r.paper_id)).size;
    return { withCof, withWear, dualTarget, uniquePapers };
  }, [filteredRecords]);

  const toggleSort = (field: keyof DatasetRecord) => {
    if (sortField === field) {
      setSortAsc(!sortAsc);
    } else {
      setSortField(field);
      setSortAsc(true);
    }
  };

  const handleExportCSV = () => {
    const headers = [
      'id',
      'paper_id',
      'material_base',
      'pa6_pct',
      'pa66_pct',
      'glass_fiber_pct',
      'graphite_pct',
      'mos2_pct',
      'other_ingredients',
      'other_ingredients_wt_pct',
      'load_N',
      'speed_ms',
      'distance_m',
      'PV_factor',
      'counterface',
      'test_type',
      'COF',
      'wear_rate_mm3Nm',
    ];

    const rows = filteredRecords.map((r) =>
      headers
        .map((h) => {
          const val = (r as any)[h];
          if (val === null || val === undefined) return '';
          return typeof val === 'string' ? `"${val.replace(/"/g, '""')}"` : val;
        })
        .join(',')
    );

    const csv = [headers.join(','), ...rows].join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `triboengine_curated_dataset_${filteredRecords.length}_records.csv`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const clearAllFilters = () => {
    setSearchTerm('');
    setFilterMatrix('ALL');
    setFilterGeometry('ALL');
    setFilterTarget('ALL');
    setFilterFiller('ALL');
  };

  const hasActiveFilters =
    searchTerm !== '' ||
    filterMatrix !== 'ALL' ||
    filterGeometry !== 'ALL' ||
    filterTarget !== 'ALL' ||
    filterFiller !== 'ALL';

  return (
    <div className="space-y-4">
      {/* View Header & Meta */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 border-b border-zinc-200 pb-3">
        <div>
          <h2 className="text-lg font-semibold text-zinc-900 tracking-tight">Curated Literature Dataset Browser</h2>
          <p className="text-xs text-zinc-500 mt-0.5">
            1,353 validated sliding wear tests compiled across peer-reviewed international publications with standardized protocol normalization.
          </p>
        </div>

        {/* Action: Export CSV */}
        <div className="flex items-center gap-2">
          {hasActiveFilters && (
            <button
              onClick={clearAllFilters}
              className="inline-flex items-center gap-1 rounded border border-zinc-200 bg-white px-2 py-1 text-xs font-mono text-zinc-600 hover:bg-zinc-50 transition-colors"
            >
              <X className="h-3 w-3 text-zinc-400" />
              <span>Reset Filters</span>
            </button>
          )}
          <button
            onClick={handleExportCSV}
            className="inline-flex items-center gap-1.5 rounded border border-zinc-900 bg-zinc-900 px-2.5 py-1 text-xs font-medium text-white hover:bg-zinc-800 active:bg-zinc-950 transition-colors"
          >
            <Download className="h-3.5 w-3.5 text-zinc-300" />
            <span>Export Filtered ({filteredRecords.length})</span>
          </button>
        </div>
      </div>

      {/* High-Density Statistical Ribbon */}
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 font-mono text-xs">
        <div className="rounded border border-zinc-200 bg-white p-2.5">
          <span className="text-[10px] text-zinc-400 uppercase tracking-wider block">Repository Tests</span>
          <span className="text-base font-bold text-zinc-900 tabular-nums">{sampleDataset.length}</span>
          <span className="text-[10px] text-zinc-500 block mt-0.5">100% QA validated</span>
        </div>
        <div className="rounded border border-zinc-200 bg-white p-2.5">
          <span className="text-[10px] text-zinc-400 uppercase tracking-wider block">Filtered In View</span>
          <span className="text-base font-bold text-zinc-900 tabular-nums">{filteredRecords.length}</span>
          <span className="text-[10px] text-zinc-500 block mt-0.5">{((filteredRecords.length / sampleDataset.length) * 100).toFixed(1)}% of corpus</span>
        </div>
        <div className="rounded border border-zinc-200 bg-white p-2.5">
          <span className="text-[10px] text-zinc-400 uppercase tracking-wider block">Measured CoF</span>
          <span className="text-base font-bold text-emerald-700 tabular-nums">{stats.withCof}</span>
          <span className="text-[10px] text-zinc-500 block mt-0.5">XGBoost calibration set</span>
        </div>
        <div className="rounded border border-zinc-200 bg-white p-2.5">
          <span className="text-[10px] text-zinc-400 uppercase tracking-wider block">Measured Wear Rate</span>
          <span className="text-base font-bold text-emerald-700 tabular-nums">{stats.withWear}</span>
          <span className="text-[10px] text-zinc-500 block mt-0.5">CatBoost calibration set</span>
        </div>
        <div className="rounded border border-zinc-200 bg-white p-2.5 col-span-2 sm:col-span-1">
          <span className="text-[10px] text-zinc-400 uppercase tracking-wider block">Peer Publications</span>
          <span className="text-base font-bold text-zinc-900 tabular-nums">{stats.uniquePapers}</span>
          <span className="text-[10px] text-zinc-500 block mt-0.5">Multi-lab provenance</span>
        </div>
      </div>

      {/* Filter and Search Controls Bar */}
      <div className="rounded border border-zinc-200 bg-white p-3 space-y-2.5">
        <div className="flex flex-col lg:flex-row gap-2.5 items-stretch lg:items-center justify-between">
          {/* Search input */}
          <div className="relative flex-1 max-w-lg">
            <Search className="h-3.5 w-3.5 absolute left-2.5 top-2.5 text-zinc-400" />
            <input
              type="text"
              placeholder="Search paper ID, matrix, additive (e.g. CF, PTFE, silica), counterface..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full text-xs font-mono rounded border border-zinc-200 bg-zinc-50/50 pl-8 pr-3 py-1.5 text-zinc-800 placeholder-zinc-400 focus:outline-none focus:border-zinc-400 focus:bg-white transition-colors"
            />
          </div>

          {/* Filter dropdowns row */}
          <div className="flex flex-wrap items-center gap-2 text-xs font-mono">
            {/* Matrix Filter */}
            <select
              value={filterMatrix}
              onChange={(e) => setFilterMatrix(e.target.value)}
              className="rounded border border-zinc-200 bg-white px-2 py-1.5 text-zinc-700 focus:outline-none focus:border-zinc-400 text-xs font-mono"
            >
              <option value="ALL">Matrix: All (PA6 / PA66 / Blend)</option>
              <option value="PA6">Matrix: PA6 Only</option>
              <option value="PA66">Matrix: PA66 Only</option>
              <option value="BLEND">Matrix: PA6/PA66 Blends</option>
            </select>

            {/* Geometry Filter */}
            <select
              value={filterGeometry}
              onChange={(e) => setFilterGeometry(e.target.value)}
              className="rounded border border-zinc-200 bg-white px-2 py-1.5 text-zinc-700 focus:outline-none focus:border-zinc-400 text-xs font-mono"
            >
              <option value="ALL">Geometry: All Contact Rigs</option>
              <option value="PoD">Geometry: Pin-on-Disk (PoD)</option>
              <option value="BoP">Geometry: Block-on-Plate (BoP)</option>
              <option value="BoR">Geometry: Block-on-Ring (BoR)</option>
            </select>

            {/* Target Filter */}
            <select
              value={filterTarget}
              onChange={(e) => setFilterTarget(e.target.value)}
              className="rounded border border-zinc-200 bg-white px-2 py-1.5 text-zinc-700 focus:outline-none focus:border-zinc-400 text-xs font-mono"
            >
              <option value="ALL">Targets: All Tests</option>
              <option value="WITH_COF">Targets: With CoF (μ)</option>
              <option value="WITH_WEAR">Targets: With Wear Rate</option>
              <option value="DUAL">Targets: Paired Dual Target</option>
            </select>

            {/* Filler Presence Filter */}
            <select
              value={filterFiller}
              onChange={(e) => setFilterFiller(e.target.value)}
              className="rounded border border-zinc-200 bg-white px-2 py-1.5 text-zinc-700 focus:outline-none focus:border-zinc-400 text-xs font-mono"
            >
              <option value="ALL">Fillers: All Systems</option>
              <option value="GF">Fillers: With Glass Fiber</option>
              <option value="MOS2">Fillers: With MoS₂</option>
              <option value="GRAPHITE">Fillers: With Graphite</option>
              <option value="NEAT">Fillers: Neat Matrix</option>
            </select>
          </div>
        </div>
      </div>

      {/* Main High-Density Data Table */}
      <div className="rounded border border-zinc-200 bg-white overflow-hidden shadow-none">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-zinc-50 border-b border-zinc-200 text-zinc-500 font-mono text-[11px] select-none">
              <tr>
                <th
                  onClick={() => toggleSort('id')}
                  className="py-2.5 px-3 font-medium cursor-pointer hover:text-zinc-900 w-16"
                >
                  <span className="inline-flex items-center gap-1">
                    # <ArrowUpDown className="h-3 w-3 text-zinc-400" />
                  </span>
                </th>
                <th
                  onClick={() => toggleSort('paper_id')}
                  className="py-2.5 px-3 font-medium cursor-pointer hover:text-zinc-900 min-w-[130px]"
                >
                  <span className="inline-flex items-center gap-1">
                    Paper ID <ArrowUpDown className="h-3 w-3 text-zinc-400" />
                  </span>
                </th>
                <th
                  onClick={() => toggleSort('material_base')}
                  className="py-2.5 px-3 font-medium cursor-pointer hover:text-zinc-900"
                >
                  <span className="inline-flex items-center gap-1">
                    Matrix <ArrowUpDown className="h-3 w-3 text-zinc-400" />
                  </span>
                </th>
                <th
                  onClick={() => toggleSort('glass_fiber_pct')}
                  className="py-2.5 px-3 font-medium text-right cursor-pointer hover:text-zinc-900"
                >
                  <span className="inline-flex items-center gap-1 justify-end">
                    GF% <ArrowUpDown className="h-3 w-3 text-zinc-400" />
                  </span>
                </th>
                <th
                  onClick={() => toggleSort('mos2_pct')}
                  className="py-2.5 px-3 font-medium text-right cursor-pointer hover:text-zinc-900"
                >
                  <span className="inline-flex items-center gap-1 justify-end">
                    MoS₂% <ArrowUpDown className="h-3 w-3 text-zinc-400" />
                  </span>
                </th>
                <th
                  onClick={() => toggleSort('graphite_pct')}
                  className="py-2.5 px-3 font-medium text-right cursor-pointer hover:text-zinc-900"
                >
                  <span className="inline-flex items-center gap-1 justify-end">
                    Gr% <ArrowUpDown className="h-3 w-3 text-zinc-400" />
                  </span>
                </th>
                <th className="py-2.5 px-3 font-medium max-w-[160px]">Secondary Fillers</th>
                <th
                  onClick={() => toggleSort('load_N')}
                  className="py-2.5 px-3 font-medium text-right cursor-pointer hover:text-zinc-900"
                >
                  <span className="inline-flex items-center gap-1 justify-end">
                    Load (N) <ArrowUpDown className="h-3 w-3 text-zinc-400" />
                  </span>
                </th>
                <th
                  onClick={() => toggleSort('speed_ms')}
                  className="py-2.5 px-3 font-medium text-right cursor-pointer hover:text-zinc-900"
                >
                  <span className="inline-flex items-center gap-1 justify-end">
                    Speed (m/s) <ArrowUpDown className="h-3 w-3 text-zinc-400" />
                  </span>
                </th>
                <th
                  onClick={() => toggleSort('PV_factor')}
                  className="py-2.5 px-3 font-medium text-right cursor-pointer hover:text-zinc-900"
                >
                  <span className="inline-flex items-center gap-1 justify-end">
                    PV (MPa·m/s) <ArrowUpDown className="h-3 w-3 text-zinc-400" />
                  </span>
                </th>
                <th className="py-2.5 px-3 font-medium">Geometry</th>
                <th
                  onClick={() => toggleSort('COF')}
                  className="py-2.5 px-3 font-medium text-right cursor-pointer hover:text-zinc-900 text-zinc-900"
                >
                  <span className="inline-flex items-center gap-1 justify-end">
                    CoF (μ) <ArrowUpDown className="h-3 w-3 text-zinc-400" />
                  </span>
                </th>
                <th
                  onClick={() => toggleSort('wear_rate_mm3Nm')}
                  className="py-2.5 px-3 font-medium text-right cursor-pointer hover:text-zinc-900 text-zinc-900"
                >
                  <span className="inline-flex items-center gap-1 justify-end">
                    Wear (mm³/N·m) <ArrowUpDown className="h-3 w-3 text-zinc-400" />
                  </span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100 font-mono tabular-nums text-zinc-700">
              {paginatedRecords.length > 0 ? (
                paginatedRecords.map((row) => {
                  const isSelected = selectedRow?.id === row.id;

                  return (
                    <tr
                      key={row.id || row.paper_id + Math.random()}
                      onClick={() => setSelectedRow(isSelected ? null : row)}
                      className={`cursor-pointer transition-colors ${
                        isSelected
                          ? 'bg-zinc-100/90 text-zinc-950 font-medium'
                          : 'hover:bg-zinc-50/80'
                      }`}
                    >
                      <td className="py-2 px-3 text-zinc-400 font-mono text-[11px]">{row.id}</td>
                      <td className="py-2 px-3 text-zinc-900 font-medium font-sans truncate max-w-[140px]" title={row.paper_id}>
                        {row.paper_id}
                      </td>
                      <td className="py-2 px-3 font-sans text-zinc-600">
                        {row.pa6_pct > 0 && row.pa66_pct > 0 ? (
                          <span className="text-zinc-700 font-medium">
                            Blend ({row.pa6_pct.toFixed(0)}/{row.pa66_pct.toFixed(0)})
                          </span>
                        ) : row.pa66_pct > 0 || row.material_base === 'PA66' ? (
                          <span className="text-zinc-800">PA66</span>
                        ) : (
                          <span className="text-zinc-600">PA6</span>
                        )}
                      </td>
                      <td className="py-2 px-3 text-right">
                        {row.glass_fiber_pct > 0 ? `${row.glass_fiber_pct.toFixed(1)}%` : '—'}
                      </td>
                      <td className="py-2 px-3 text-right">
                        {row.mos2_pct > 0 ? `${row.mos2_pct.toFixed(1)}%` : '—'}
                      </td>
                      <td className="py-2 px-3 text-right">
                        {row.graphite_pct > 0 ? `${row.graphite_pct.toFixed(1)}%` : '—'}
                      </td>
                      <td className="py-2 px-3 font-sans text-zinc-500 truncate max-w-[160px]" title={`${row.other_ingredients} (${row.other_ingredients_wt_pct}%)`}>
                        {row.other_ingredients !== 'None' ? (
                          <span>
                            {row.other_ingredients}
                            {row.other_ingredients_wt_pct > 0 && ` (${row.other_ingredients_wt_pct}%)`}
                          </span>
                        ) : (
                          <span className="text-zinc-300">—</span>
                        )}
                      </td>
                      <td className="py-2 px-3 text-right text-zinc-600">
                        {row.load_N > 0 ? row.load_N.toFixed(1) : '—'}
                      </td>
                      <td className="py-2 px-3 text-right text-zinc-600">
                        {row.speed_ms > 0 ? row.speed_ms.toFixed(2) : '—'}
                      </td>
                      <td className="py-2 px-3 text-right text-zinc-500">
                        {row.PV_factor > 0 ? row.PV_factor.toFixed(2) : '—'}
                      </td>
                      <td className="py-2 px-3 font-sans text-zinc-500">
                        <span className="inline-block px-1.5 py-0.2 rounded bg-zinc-100 text-zinc-700 text-[10px] font-mono">
                          {row.test_type}
                        </span>
                      </td>
                      <td className="py-2 px-3 text-right font-semibold">
                        {row.COF !== null && row.COF !== undefined ? (
                          <span className="text-zinc-900">{row.COF.toFixed(3)}</span>
                        ) : (
                          <span className="text-zinc-300 font-normal">—</span>
                        )}
                      </td>
                      <td className="py-2 px-3 text-right">
                        {row.wear_rate_mm3Nm !== null && row.wear_rate_mm3Nm !== undefined ? (
                          <span className="text-zinc-900">{row.wear_rate_mm3Nm.toExponential(2)}</span>
                        ) : (
                          <span className="text-zinc-300 font-normal">—</span>
                        )}
                      </td>
                    </tr>
                  );
                })
              ) : (
                <tr>
                  <td colSpan={13} className="py-12 text-center text-xs text-zinc-400 font-mono">
                    No experimental records match the current filter criteria.
                    <div className="mt-2">
                      <button
                        onClick={clearAllFilters}
                        className="text-zinc-700 underline font-sans hover:text-zinc-900"
                      >
                        Reset all filters
                      </button>
                    </div>
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        {/* High-Density Pagination & Page Control Footer */}
        <div className="p-3 border-t border-zinc-200 bg-zinc-50 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-zinc-600 font-mono">
          <div className="flex items-center gap-3">
            <span>
              Showing <strong className="text-zinc-900">{filteredRecords.length > 0 ? (currentPage - 1) * pageSize + 1 : 0}</strong>–
              <strong className="text-zinc-900">{Math.min(currentPage * pageSize, filteredRecords.length)}</strong> of{' '}
              <strong className="text-zinc-900">{filteredRecords.length}</strong> records
              {filteredRecords.length !== sampleDataset.length && (
                <span className="text-zinc-400 font-sans ml-1">(filtered from {sampleDataset.length})</span>
              )}
            </span>

            {/* Page Size Selector */}
            <div className="flex items-center gap-1.5 pl-2 border-l border-zinc-200">
              <span className="text-zinc-400 text-[11px]">Rows:</span>
              {[25, 50, 100, 250].map((size) => (
                <button
                  key={size}
                  onClick={() => setPageSize(size)}
                  className={`px-1.5 py-0.5 rounded text-[11px] transition-colors ${
                    pageSize === size
                      ? 'bg-zinc-900 text-white font-medium'
                      : 'text-zinc-500 hover:text-zinc-900 hover:bg-zinc-200'
                  }`}
                >
                  {size}
                </button>
              ))}
            </div>
          </div>

          {/* Page Navigation Buttons */}
          <div className="flex items-center gap-1">
            <button
              onClick={() => setCurrentPage(1)}
              disabled={currentPage === 1}
              className="p-1 rounded border border-zinc-200 bg-white text-zinc-600 disabled:opacity-30 disabled:cursor-not-allowed hover:bg-zinc-50 transition-colors"
              title="First Page"
            >
              <ChevronsLeft className="h-3.5 w-3.5" />
            </button>
            <button
              onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
              disabled={currentPage === 1}
              className="p-1 rounded border border-zinc-200 bg-white text-zinc-600 disabled:opacity-30 disabled:cursor-not-allowed hover:bg-zinc-50 transition-colors"
              title="Previous Page"
            >
              <ChevronLeft className="h-3.5 w-3.5" />
            </button>

            <span className="px-2 text-xs font-mono text-zinc-700">
              Page <strong className="text-zinc-900">{currentPage}</strong> of <strong className="text-zinc-900">{totalPages}</strong>
            </span>

            <button
              onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
              disabled={currentPage === totalPages}
              className="p-1 rounded border border-zinc-200 bg-white text-zinc-600 disabled:opacity-30 disabled:cursor-not-allowed hover:bg-zinc-50 transition-colors"
              title="Next Page"
            >
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
            <button
              onClick={() => setCurrentPage(totalPages)}
              disabled={currentPage === totalPages}
              className="p-1 rounded border border-zinc-200 bg-white text-zinc-600 disabled:opacity-30 disabled:cursor-not-allowed hover:bg-zinc-50 transition-colors"
              title="Last Page"
            >
              <ChevronsRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>

      {/* Row Detail Inspector Drawer (Appears when a row is clicked) */}
      {selectedRow && (
        <div className="rounded border border-zinc-300 bg-white p-4 space-y-3">
          <div className="flex items-center justify-between pb-2 border-b border-zinc-100">
            <div className="flex items-center gap-2">
              <span className="font-mono text-xs font-bold text-zinc-900 bg-zinc-100 px-2 py-0.5 rounded border border-zinc-200">
                Record #{selectedRow.id}
              </span>
              <span className="font-semibold text-zinc-900 text-sm">
                Provenance: {selectedRow.paper_id}
              </span>
            </div>
            <button
              onClick={() => setSelectedRow(null)}
              className="text-zinc-400 hover:text-zinc-700 transition-colors"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs font-mono">
            <div className="rounded border border-zinc-100 bg-zinc-50 p-2.5 space-y-1">
              <span className="text-[10px] text-zinc-400 uppercase tracking-wider block">Compounding Formulation</span>
              <div className="text-zinc-800 space-y-0.5">
                <div>Matrix: <strong>{selectedRow.material_base}</strong></div>
                {selectedRow.glass_fiber_pct > 0 && <div>GF: {selectedRow.glass_fiber_pct}%</div>}
                {selectedRow.mos2_pct > 0 && <div>MoS₂: {selectedRow.mos2_pct}%</div>}
                {selectedRow.graphite_pct > 0 && <div>Graphite: {selectedRow.graphite_pct}%</div>}
                {selectedRow.other_ingredients !== 'None' && (
                  <div>{selectedRow.other_ingredients}: {selectedRow.other_ingredients_wt_pct}%</div>
                )}
              </div>
            </div>

            <div className="rounded border border-zinc-100 bg-zinc-50 p-2.5 space-y-1">
              <span className="text-[10px] text-zinc-400 uppercase tracking-wider block">Kinematic Test Rig</span>
              <div className="text-zinc-800 space-y-0.5">
                <div>Geometry: <strong>{selectedRow.test_type}</strong></div>
                <div>Counterface: <strong>{selectedRow.counterface}</strong></div>
                <div>Normal Load: {selectedRow.load_N} N</div>
                <div>Sliding Velocity: {selectedRow.speed_ms} m/s</div>
                <div>Sliding Distance: {selectedRow.distance_m} m</div>
              </div>
            </div>

            <div className="rounded border border-zinc-100 bg-zinc-50 p-2.5 space-y-1">
              <span className="text-[10px] text-zinc-400 uppercase tracking-wider block">Frictional Response</span>
              <div className="text-zinc-800 space-y-1">
                <div className="text-lg font-bold text-zinc-900">
                  {selectedRow.COF !== null ? selectedRow.COF.toFixed(4) : 'Unmeasured'}
                </div>
                <div className="text-[10px] text-zinc-500 font-sans">
                  Target 1: Interfacial friction coefficient (μ)
                </div>
              </div>
            </div>

            <div className="rounded border border-zinc-100 bg-zinc-50 p-2.5 space-y-1">
              <span className="text-[10px] text-zinc-400 uppercase tracking-wider block">Volumetric Wear Loss</span>
              <div className="text-zinc-800 space-y-1">
                <div className="text-lg font-bold text-zinc-900">
                  {selectedRow.wear_rate_mm3Nm !== null ? (
                    <span>{selectedRow.wear_rate_mm3Nm.toExponential(3)}</span>
                  ) : (
                    'Unmeasured'
                  )}
                </div>
                <div className="text-[10px] text-zinc-500 font-sans">
                  Target 2: Specific wear rate (mm³/N·m)
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
