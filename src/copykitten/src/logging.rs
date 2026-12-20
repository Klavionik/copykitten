use flexi_logger::{FileSpec, LogSpecification, Logger, WriteMode, opt_format};
use std::str::FromStr;
use std::sync::OnceLock;

static INIT: OnceLock<()> = OnceLock::new();

pub fn is_enabled() -> bool {
    std::env::var_os("COPYKITTEN_DEBUG").is_some_and(|value| !value.is_empty())
}

pub fn init() {
    if !is_enabled() {
        return;
    }

    INIT.get_or_init(|| {
        let spec = LogSpecification::from_str("copykitten=debug")
            .expect("Hardcoded log spec should be parseable.");

        let mut logger = Logger::with(spec).format(opt_format);

        if let Some(path) = std::env::var_os("COPYKITTEN_LOG_DIR") {
            logger = logger
                .log_to_file(
                    FileSpec::default()
                        .directory(path)
                        .basename("copykitten")
                        .suffix("log"),
                )
                .write_mode(WriteMode::Direct);
        } else {
            logger = logger.log_to_stderr();
        }

        let _ = logger.start();
    });
}
