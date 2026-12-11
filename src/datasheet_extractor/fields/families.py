"""Field lists for every part family robotparts has, beside ACTUATOR: a bare BLDC motor, a gearbox, a FOC drive board,
an integrated servo, a power part (supply, relay, regen clamp), a camera (2D, RGB-D, line scan), a bus adapter, a
compute box and a connector.

    from datasheet_extractor.fields import BLDC_MOTOR, GEARBOX, FOC_CONTROLLER, for_family

    extract_datasheet(source, for_family("gearbox"), keep_unlisted=True)

WHY these keys (Zach, 2026-12-11: "update all parts to actually use datasheet extract to generate all the sources"):
each list names robot_models' canonical parameters for its family (robot_models.actuators.servo BldcMotor, Gearbox,
FocController, IntegratedServo: the names `<Type>.from_part` reads), then robotparts' registry keys for the families
robot_models has no type for (`schemas/registry.json` keys and its `key_specs` per category). A field shared with
ACTUATOR is ACTUATOR's own `Field` (one set of labels to grow), with the family's guidance where it reads differently
(a bare motor's torque is at its shaft, there is no gearbox to be after).

Each list is a starting point, not a whitelist: run with `keep_unlisted=True` and every other value the sheet prints
comes along under its printed name.
"""

from __future__ import annotations

import dataclasses

from . import Field, FieldList, by_key
from .actuator import ACTUATOR

_A = by_key(ACTUATOR)


def _same(key: str, **changes) -> Field:
    """ACTUATOR's field for `key`, with `changes` (guidance or definition for this family)."""
    return dataclasses.replace(_A[key], **changes) if changes else _A[key]


def _field(key, labels, units=("",), **options) -> Field:
    return Field(key=key, labels=labels, units=units, per_model=options.pop("per_model", True), **options)


# --- shared rows -------------------------------------------------------------------------------------------------

KT = _field("kt", ("torque constant", "kt", "扭矩常数", "转矩常数", "力矩常数"), ("N·m/A", "mN·m/A"),
            guidance="the torque constant, torque per ampere, as printed (note whether it is per A rms or peak)",
            definition="Torque constant: ROTOR torque per ampere of phase current (robot_models BldcMotor.kt). A "
                       "source that states it per A rms says so; the consumer converts.")
BACK_EMF = _field("back_emf_constant", ("back emf constant", "back-emf constant", "back emf", "voltage constant", "ke",
                                        "反电动势常数", "反电势常数", "反电势系数"),
                  ("V/krpm",), guidance="the line-to-line back-EMF per speed, as printed",
                  definition="Line-to-line back-EMF per speed (catalogue name).")
INDUCTANCE = _field("inductance_line_to_line", ("phase to phase inductance", "line to line inductance",
                                                "inter phase inductance", "inductance", "线电感", "相间电感"),
                    ("mH", "µH", "H"), guidance="the winding inductance between two motor leads",
                    definition="Winding inductance between two leads (line to line).")
RATED_CURRENT = _field("rated_phase_current", ("rated current", "nominal current", "continuous current",
                                                "额定电流"), ("A",),
                       guidance="the continuous (rated) phase current at rated torque",
                       definition="Continuous phase current at rated torque (catalogue name).")
PEAK_CURRENT = _field("max_phase_current", ("peak current", "max current", "maximum current", "max. current",
                                            "stall current", "instantaneous current", "峰值电流", "最大电流", "堵转电流",
                                            "瞬时最大电流"), ("A",),
                      guidance="the peak (maximum, stall) phase current",
                      definition="Peak phase current, at peak torque (catalogue name).")
ENCODER_LINES = _field("encoder_lines", ("encoder lines", "encoder resolution", "encoder", "ppr", "lines", "编码器线数",
                                         "编码器"), ("",), integer=True,
                       guidance="encoder lines (pulses) per rotor turn, only where the source counts lines or pulses",
                       definition="Encoder lines (pulses) per rotor turn (catalogue name).")
ENCODER_BITS = _field("encoder_bits", ("encoder bits", "encoder resolution", "encoder precision",
                                       "resolution of encoder", "编码器精度", "编码器分辨率"), ("",), integer=True,
                      guidance="encoder resolution in bits per turn, only where the source says bits",
                      definition="Encoder resolution in bits per rotor turn (catalogue name).")
EFFICIENCY = _field("efficiency", ("efficiency", "效率", "传动效率"), ("%",),
                    guidance="the reducer's efficiency, power out over power in",
                    definition="Power out over power in, at the source's operating point.")
GEARBOX_INERTIA = _field("gearbox_input_inertia", ("moment of inertia", "inertia", "input inertia", "转动惯量"),
                         ("kg·cm²", "kg·m²", "kg·mm²", "g·cm²", "g·mm²"),
                         guidance="the gearbox's inertia referred to its INPUT shaft",
                         definition="Inertia of the gearbox referred to its INPUT shaft, where datasheets quote it.")
AXIAL_LOAD = _field("max_axial_load", ("axial load", "max axial load", "maximum axial load", "max. axial load",
                                       "shaft maximum axial load", "permissible axial load", "轴向负载", "轴向最大负载",
                                       "最大轴向负载", "轴向力"), ("N", "kN"),
                    guidance="the largest axial load on the output", definition="Largest axial load on the output.")
RADIAL_LOAD = _field("max_radial_load", ("radial load", "max radial load", "maximum radial load", "max. radial load",
                                         "shaft maximum radial load", "permissible radial load", "径向负载", "径向最大负载",
                                         "最大径向负载", "径向力"), ("N", "kN"),
                     guidance="the largest radial load on the output", definition="Largest radial load on the output.")
IP_RATING = _field("ip_rating", ("ip rating", "protection class", "protection grade", "protection level",
                                 "waterproof rating", "ingress protection", "防护等级"), ("",), kind="text",
                   guidance="the IP code as printed (IP54, IP65)", definition="Ingress protection code.")
TEMPERATURE_MIN = _field("operating_temperature_min", ("operating temperature", "working temperature",
                                                       "ambient temperature", "工作温度", "使用温度", "环境温度"),
                         ("°C",), guidance="the lowest temperature of the stated operating range (-20 in '-20~80 °C')",
                         definition="Lowest ambient temperature the part is rated to run in.")
TEMPERATURE_MAX = _field("operating_temperature_max", ("operating temperature", "working temperature",
                                                       "ambient temperature", "max temperature", "工作温度", "使用温度",
                                                       "环境温度"),
                         ("°C",), guidance="the highest temperature of the stated operating range (80 in '-20~80 °C')",
                         definition="Highest ambient temperature the part is rated to run in.")
CONTINUOUS_CURRENT = _field("continuous_current", ("continuous current", "rated current", "current rating",
                                                   "max current", "maximum current", "额定电流"), ("A",),
                            guidance="the current the part carries continuously",
                            definition="Current the part carries continuously (a power part's, not a motor phase's).")
BITRATE = _field("bitrate_max", ("bitrate", "bit rate", "baud rate", "data rate", "max bitrate", "speed", "波特率"),
                 ("Mbit/s", "kbit/s", "bit/s"), guidance="the highest bus bitrate the part supports",
                 definition="Highest bus bitrate the part supports.")
POWER_TYPICAL = _field("power_typical", ("power consumption", "typical power", "power", "功耗"), ("W",),
                       guidance="the electrical power the part draws in normal use",
                       definition="Electrical power drawn in normal use.")


# --- the families ------------------------------------------------------------------------------------------------

BLDC_MOTOR: FieldList = (
    _same("peak_torque", guidance="the peak (maximum, stall) torque at the motor's shaft"),
    _same("rated_torque", guidance="the rated (continuous, nominal) torque at the motor's shaft"),
    _same("max_output_speed", guidance="the no-load (maximum) speed of the motor's shaft"),
    _same("rated_speed", guidance="the speed at rated torque"),
    _same("rated_power", guidance="the rated (continuous) mechanical output power"),
    _same("nominal_voltage"), _same("voltage_min"), _same("voltage_max"),
    RATED_CURRENT, PEAK_CURRENT, _same("kv"), KT, BACK_EMF, _same("resistance_line_to_line"), INDUCTANCE,
    _same("pole_pairs"), ENCODER_LINES, ENCODER_BITS, _same("mass"),
    _same("rotor_inertia"),
    _field("flange_size", ("flange size", "flange", "frame size", "机座号", "法兰尺寸"), ("mm", "m"),
           guidance="the square flange's edge (60 for a 60 mm frame)", definition="Square flange edge (catalogue name)."),
    _field("body_length", ("body length", "motor length", "length", "机身长度", "电机长度"), ("mm", "m"),
           guidance="the body length behind the flange, without the shaft",
           definition="Body length behind the flange, without the shaft (catalogue name)."),
    _field("shaft_diameter", ("shaft diameter", "output shaft", "shaft", "轴径", "出轴直径"), ("mm", "m"),
           guidance="the output shaft's diameter", definition="Output shaft diameter (catalogue name)."),
    _same("outer_diameter"), _same("axial_length"),
)

GEARBOX: FieldList = (
    _same("gear_ratio"),
    _same("rated_torque", guidance="the rated (continuous, nominal) output torque"),
    _same("peak_torque", guidance="the peak (maximum permissible) output torque for operation; a momentary or "
                                  "emergency-stop torque is a separate value"),
    _same("backlash"), EFFICIENCY, GEARBOX_INERTIA, _same("mass"), _same("outer_diameter"), _same("axial_length"),
    AXIAL_LOAD, RADIAL_LOAD,
    _field("rated_input_speed", ("rated input speed", "nominal input speed", "额定输入转速"), ("rpm",),
           guidance="the rated speed at the INPUT shaft", definition="Rated speed at the input shaft."),
    _field("max_input_speed", ("max input speed", "max. input speed", "maximum input speed", "最大输入转速"), ("rpm",),
           guidance="the maximum speed at the INPUT shaft", definition="Maximum speed at the input shaft."),
    _field("torsional_stiffness", ("torsional stiffness", "torsional rigidity", "扭转刚度"),
           ("N·m/arcmin", "N·m/rad"), guidance="the torsional stiffness at the output",
           definition="Torsional stiffness at the output."),
    IP_RATING, TEMPERATURE_MIN, TEMPERATURE_MAX,
    _field("life", ("life", "service life", "lifetime", "寿命", "使用寿命"), ("h",),
           guidance="the rated service life in hours", definition="Rated service life."),
)

FOC_CONTROLLER: FieldList = (
    _same("voltage_min", guidance="the lowest supply (bus) voltage of the board's stated input range"),
    _same("voltage_max", guidance="the highest supply (bus) voltage of the board's stated input range"),
    _same("nominal_voltage"),
    dataclasses.replace(PEAK_CURRENT, labels=PEAK_CURRENT.labels + ("peak phase current", "max phase current",
                                                                    "phase current")),
    _field("continuous_phase_current", ("continuous current", "continuous phase current", "rated current",
                                        "sustained current", "持续电流", "额定电流"), ("A",),
           guidance="the phase current the board sustains without added cooling",
           definition="Phase current the board sustains without added cooling (catalogue name)."),
    _field("peak_power", ("peak power", "max power", "maximum power", "peak electrical power", "峰值功率", "最大功率"),
           ("W",), guidance="the peak electrical power the board passes; keep its stated conditions in `note`",
           definition="Peak electrical power the board passes (catalogue name)."),
    _field("pwm_frequency", ("pwm frequency", "pwm rate", "switching frequency", "pwm", "开关频率"), ("kHz", "Hz"),
           guidance="the PWM switching frequency", definition="PWM switching frequency the board runs at."),
    _field("current_loop_bandwidth", ("current loop bandwidth", "torque bandwidth", "current bandwidth", "电流环带宽"),
           ("kHz", "Hz"), guidance="the closed-loop current (torque) bandwidth",
           definition="The drive's closed-loop current (torque) bandwidth."),
    _field("command_latency", ("latency", "command latency", "response time"), ("ms", "µs", "s"),
           guidance="the time from a command to the drive's first response",
           definition="Time from a command reaching the drive to its first response."),
    _same("mass"), _same("buses"), BITRATE,
    _field("encoder_bits", ENCODER_BITS.labels + ("magnetic encoder", "onboard encoder"), ("",), integer=True,
           guidance="the onboard encoder's resolution in bits", definition=ENCODER_BITS.definition),
    TEMPERATURE_MIN, TEMPERATURE_MAX,
)

INTEGRATED_SERVO: FieldList = ACTUATOR + (
    KT, INDUCTANCE, RATED_CURRENT, PEAK_CURRENT, ENCODER_BITS, EFFICIENCY, AXIAL_LOAD, RADIAL_LOAD,
    _field("output_inertia", ("output inertia", "inertia at output", "输出端惯量"),
           ("kg·cm²", "kg·m²", "g·cm²"), guidance="the part's own inertia about its axis, at the OUTPUT",
           definition="The part's own inertia about its axis, referred to the output."),
    IP_RATING, TEMPERATURE_MIN, TEMPERATURE_MAX,
)

POWER: FieldList = (
    _field("output_voltage", ("output voltage", "dc output voltage", "rated output voltage", "输出电压"), ("V",),
           guidance="the supply's (nominal or adjustable) output voltage",
           definition="Output voltage of a supply."),
    _same("rated_power", guidance="the rated (continuous) electrical output power"),
    _field("rated_current", ("rated current", "output current", "rated output current", "输出电流", "额定电流"), ("A",),
           guidance="the rated (continuous) output current", definition="Rated output current."),
    _field("peak_power", ("peak power", "max power", "maximum power", "峰值功率"), ("W",),
           guidance="the peak power and, in `note`, for how long", definition="Peak power the part delivers."),
    _field("peak_current", ("peak current", "max current", "maximum current", "峰值电流"), ("A",),
           guidance="the peak current and, in `note`, for how long", definition="Peak current the part delivers."),
    _same("voltage_min", guidance="the lowest input voltage of the stated range"),
    _same("voltage_max", guidance="the highest input voltage of the stated range"),
    CONTINUOUS_CURRENT,
    _field("ovp_max_voltage", ("over voltage protection", "ovp", "over-voltage", "clamp voltage", "过压保护"), ("V",),
           guidance="the voltage at which over-voltage protection acts", definition="Over-voltage protection level."),
    _same("mass"), TEMPERATURE_MIN, TEMPERATURE_MAX,
)

CAMERA: FieldList = (
    _field("resolution_h", ("resolution", "image resolution", "depth resolution", "rgb resolution", "max resolution",
                            "分辨率"), ("px", ""), integer=True,
           guidance="the horizontal pixel count (1280 in '1280 x 720')", definition="Horizontal resolution in pixels."),
    _field("resolution_v", ("resolution", "image resolution", "depth resolution", "rgb resolution", "max resolution",
                            "分辨率"), ("px", ""), integer=True,
           guidance="the vertical pixel count (720 in '1280 x 720')", definition="Vertical resolution in pixels."),
    _field("frame_rate_max", ("frame rate", "max frame rate", "frame rate max", "fps", "line rate", "帧率", "行频"),
           ("fps", "Hz", "kHz"), guidance="the highest frame (or line) rate", definition="Highest frame rate."),
    _field("shutter", ("shutter", "shutter type", "快门"), ("",), kind="text",
           guidance="global or rolling", definition="Shutter type.", allowed=("global", "rolling")),
    _field("fov_h", ("field of view", "fov", "horizontal fov", "hfov", "视场角"), ("deg",),
           guidance="the horizontal field of view", definition="Horizontal field of view."),
    _field("fov_v", ("field of view", "fov", "vertical fov", "vfov", "视场角"), ("deg",),
           guidance="the vertical field of view", definition="Vertical field of view."),
    _field("depth_range_min", ("depth range", "min depth", "minimum depth", "min-z", "ideal range", "operating range"),
           ("m", "mm"), guidance="the nearest working depth", definition="Nearest depth the camera measures."),
    _field("depth_range_max", ("depth range", "max depth", "maximum depth", "ideal range", "operating range"),
           ("m", "mm"), guidance="the farthest working depth", definition="Farthest depth the camera measures."),
    _same("buses", labels=("interface", "connector", "usb", "gige", "camera link", "data interface", "接口")),
    POWER_TYPICAL, _same("mass"), TEMPERATURE_MIN, TEMPERATURE_MAX,
)

ADAPTER: FieldList = (
    _same("buses", labels=_A["buses"].labels + ("interface", "host interface", "usb", "pcie")), BITRATE,
    _field("exchange_rate_max", ("exchange rate", "frame rate", "messages per second", "transaction rate"),
           ("Hz", "kHz"), guidance="the highest rate of complete bus exchanges", definition="Highest exchange rate."),
    _same("voltage_min"), _same("voltage_max"), POWER_TYPICAL, _same("mass"), TEMPERATURE_MIN, TEMPERATURE_MAX,
)

COMPUTE: FieldList = (
    _field("cpu_model", ("processor", "cpu", "microcontroller", "mcu", "处理器"), ("",), kind="text",
           guidance="the processor's model name as printed", definition="Processor model."),
    _field("cpu_cores", ("cores", "cpu cores", "核心数"), ("",), integer=True, guidance="the CPU core count",
           definition="CPU cores."),
    _field("cpu_clock_max", ("clock speed", "max clock", "frequency", "boost clock", "主频"), ("GHz", "MHz"),
           guidance="the highest CPU clock", definition="Highest CPU clock."),
    _field("ram", ("ram", "memory", "sram", "内存"), ("GB", "MB", "KB"), guidance="the working memory",
           definition="Working memory."),
    _field("storage", ("storage", "flash", "flash memory", "ssd", "存储"), ("GB", "TB", "MB", "KB"),
           guidance="the storage (flash) size", definition="Storage size."),
    _same("voltage_min", guidance="the lowest input voltage of the stated range"),
    _same("voltage_max", guidance="the highest input voltage of the stated range"),
    _field("lan_ports", ("ethernet", "lan", "rj45"), ("",), integer=True, guidance="Ethernet port count",
           definition="Ethernet ports."),
    _field("usb3_ports", ("usb 3", "usb3", "usb 3.0", "usb 3.2"), ("",), integer=True,
           guidance="USB 3 port count", definition="USB 3 ports."),
    _field("power_max", ("max power", "power consumption", "power", "功耗"), ("W",),
           guidance="the most electrical power it draws", definition="Most electrical power drawn."),
    _same("mass"), TEMPERATURE_MIN, TEMPERATURE_MAX,
)

CONNECTOR: FieldList = (
    CONTINUOUS_CURRENT, _same("voltage_max", guidance="the highest voltage the connector is rated for"),
    _field("contacts", ("pins", "positions", "contacts", "ways", "pin count"), ("",), integer=True,
           guidance="the number of contacts (pins)", definition="Number of contacts."),
    _field("pitch", ("pitch", "间距"), ("mm",), guidance="the contact pitch", definition="Contact pitch."),
    _same("mass"),
)

# WHY by family name and robotparts category alike: a part folder says its family (user/parts/actuators/servo/bldc),
# a catalogue record its category (registry `categories`); either finds the list.
FAMILIES: dict[str, FieldList] = {
    "actuator": ACTUATOR, "integrated_servo": INTEGRATED_SERVO, "servo": INTEGRATED_SERVO, "gearmotor": ACTUATOR,
    "bldc": BLDC_MOTOR, "bldc_motor": BLDC_MOTOR, "motor": BLDC_MOTOR,
    "gearbox": GEARBOX,
    "foc_controller": FOC_CONTROLLER, "driver": FOC_CONTROLLER,
    "power": POWER, "psu": POWER,
    "camera": CAMERA, "rgbd": CAMERA, "sensor": CAMERA,
    "adapter": ADAPTER, "can": ADAPTER, "cameralink": ADAPTER,
    "compute": COMPUTE,
    "connector": CONNECTOR, "connectors": CONNECTOR,
}


def for_family(name: str | None) -> FieldList | None:
    """The field list for a family or robotparts category name (`bldc`, `gearbox`, `driver`, `psu`, ...), or None
    for a family with none (structure, fasteners: read everything the sheet prints)."""
    return FAMILIES.get((name or "").lower().replace("-", "_"))
