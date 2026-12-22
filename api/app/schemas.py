from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120, pattern=r"^[^\x00]+$")]
NonnegativeInt = Annotated[int, Field(strict=True, ge=0, le=2_147_483_647)]
PositiveInt = Annotated[int, Field(strict=True, gt=0, le=2_147_483_647)]
PixelError = Annotated[float, Field(ge=0, allow_inf_nan=False)]


class ExperimentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset: Name = Field(description="Набор микроскопических траекторий")
    model: Name = Field(description="Модель или вариант эксперимента")
    seed: NonnegativeInt = Field(description="Зерно генератора при обучении")
    window_start: NonnegativeInt = Field(description="Номер первого кадра тестового окна")
    horizon: PositiveInt = Field(description="Горизонт прогноза в кадрах")
    cells: PositiveInt = Field(description="Количество клеток в тестовом окне")
    graph_mode: Literal["dynamic", "fixed", "oracle"] = "dynamic"
    ade_px: PixelError = Field(description="Средняя ошибка положения по всем шагам, в пикселях")
    fde_px: PixelError = Field(description="Средняя ошибка положения на последнем шаге, в пикселях")


class ExperimentRead(ExperimentCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    owner: str
