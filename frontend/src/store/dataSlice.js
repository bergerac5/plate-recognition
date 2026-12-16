import { createAsyncThunk, createSlice } from "@reduxjs/toolkit";
import { deleteScan, listScans } from "../api/plates";
import { filtersSchema, firstError } from "../schemas/plate";
import { showToast } from "./toastSlice";

export const defaultFilters = {
  search: "",
  corrected: "",
  minConfidence: "",
  dateFrom: "",
  dateTo: "",
  ordering: "newest",
};

export const fetchScans = createAsyncThunk(
  "data/fetch",
  async (_, { getState, rejectWithValue }) => {
    const { filters, page, pageSize } = getState().data;
    const check = filtersSchema.safeParse(filters);
    if (!check.success) return rejectWithValue(firstError(check));
    try {
      return await listScans({ ...check.data, page, pageSize });
    } catch (e) {
      return rejectWithValue(e.message);
    }
  }
);

export const removeScan = createAsyncThunk(
  "data/remove",
  async (id, { dispatch, getState, rejectWithValue }) => {
    try {
      await deleteScan(id);
      dispatch(showToast("success", "Plate deleted successfully"));
      const { items, page } = getState().data;
      if (items.length === 1 && page > 1) dispatch(pageChanged(page - 1)); // last item on the page
      dispatch(fetchScans());
      return id;
    } catch (e) {
      dispatch(showToast("error", e.message));
      return rejectWithValue(e.message);
    }
  }
);

const initialState = {
  items: [],
  count: 0,
  totalPages: 1,
  page: 1,
  pageSize: 3,
  filters: defaultFilters,
  status: "idle", // idle | loading | ready | error
  error: null,
  requestId: null,
};

const historySlice = createSlice({
  name: "history",
  initialState,
  reducers: {
    filtersChanged(state, action) {
      state.filters = { ...state.filters, ...action.payload };
      state.page = 1;
    },
    filtersReset(state) {
      state.filters = defaultFilters;
      state.page = 1;
    },
    pageChanged(state, action) {
      state.page = action.payload;
    },
    pageSizeChanged(state, action) {
      state.pageSize = action.payload;
      state.page = 1;
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchScans.pending, (state, action) => {
        state.status = "loading";
        state.error = null;
        state.requestId = action.meta.requestId;
      })
      .addCase(fetchScans.fulfilled, (state, action) => {
        if (state.requestId !== action.meta.requestId) return; // ignore stale responses
        state.status = "ready";
        state.items = action.payload.data;
        state.count = action.payload.count;
        state.totalPages = action.payload.total_pages;
      })
      .addCase(fetchScans.rejected, (state, action) => {
        if (state.requestId !== action.meta.requestId) return;
        state.status = "error";
        state.error = action.payload ?? action.error.message;
      });
  },
});

export const { filtersChanged, filtersReset, pageChanged, pageSizeChanged } = historySlice.actions;
export default historySlice.reducer;