import { createAsyncThunk, createSlice } from "@reduxjs/toolkit";
import { deleteScan, getScan, updatePlate } from "../api/plates";
import { firstError, plateNumberSchema } from "../schemas/plate";
import { showToast } from "./toastSlice";

export const loadScan = createAsyncThunk("edit/load", async (id, { rejectWithValue }) => {
  try {
    return await getScan(id);
  } catch (e) {
    return rejectWithValue(e.message);
  }
});

export const saveEdit = createAsyncThunk(
  "edit/save",
  async (text, { dispatch, getState, rejectWithValue }) => {
    const check = plateNumberSchema.safeParse(text);
    if (!check.success) {
      const message = firstError(check);
      dispatch(showToast("error", message));
      return rejectWithValue(message);
    }
    try {
      const updated = await updatePlate(getState().edit.scan.id, check.data);
      dispatch(showToast("success", "Plate updated successfully"));
      return updated;
    } catch (e) {
      dispatch(showToast("error", e.message));
      return rejectWithValue(e.message);
    }
  }
);

export const deleteCurrent = createAsyncThunk(
  "edit/delete",
  async (_, { dispatch, getState, rejectWithValue }) => {
    try {
      await deleteScan(getState().edit.scan.id);
      dispatch(showToast("success", "Plate deleted successfully"));
    } catch (e) {
      dispatch(showToast("error", e.message));
      return rejectWithValue(e.message);
    }
  }
);

const initialState = {
  scan: null,
  status: "idle", // idle | loading | ready | error
  error: null,
  saving: false,
  deleting: false,
  requestId: null,
};

const editSlice = createSlice({
  name: "edit",
  initialState,
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(loadScan.pending, (state, action) => {
        state.scan = null; // never show the previous scan while loading another
        state.status = "loading";
        state.error = null;
        state.requestId = action.meta.requestId;
      })
      .addCase(loadScan.fulfilled, (state, action) => {
        if (state.requestId !== action.meta.requestId) return;
        state.status = "ready";
        state.scan = action.payload;
      })
      .addCase(loadScan.rejected, (state, action) => {
        if (state.requestId !== action.meta.requestId) return;
        state.status = "error";
        state.error = action.payload ?? action.error.message;
      })
      .addCase(saveEdit.pending, (state) => {
        state.saving = true;
      })
      .addCase(saveEdit.fulfilled, (state, action) => {
        state.saving = false;
        state.scan = action.payload;
      })
      .addCase(saveEdit.rejected, (state) => {
        state.saving = false;
      })
      .addCase(deleteCurrent.pending, (state) => {
        state.deleting = true;
      })
      .addCase(deleteCurrent.fulfilled, () => initialState)
      .addCase(deleteCurrent.rejected, (state) => {
        state.deleting = false;
      });
  },
});

export default editSlice.reducer;