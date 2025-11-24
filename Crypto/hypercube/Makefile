.PHONY: dist clean

challenge:
	cargo build --release
	cp target/release/hypercube ./challenge

clean:
	${RM} challenge target/ compile_commands.json
