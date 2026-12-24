use crate::CopykittenError;
use pyo3::PyErr;

pub fn raise_exc(text: &'static str) -> PyErr {
    CopykittenError::new_err(text)
}

pub fn to_exc<E: ToString>(err: E) -> PyErr {
    CopykittenError::new_err(err.to_string())
}
