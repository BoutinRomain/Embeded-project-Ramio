/*
 * breakbricks.h
 *
 *  Created on: Feb 12, 2024
 *      Author: Nirgal
 */

#ifndef RAMIO_H_
#define RAMIO_H_

#include <stdint.h>
#include "stm32g4_utils.h"
#include "stm32g4xx_hal.h"



#define SCREEN_HEIGHT	15
#define START_CO_X		152
#define START_CO_Y		112

typedef enum{
	BUTTON_LEFT = 0,
	BUTTON_CENTER,
	BUTTON_RIGHT,
}button_type_e;

typedef enum{
	ENTITY_TYPE = 0,
	CELL_X = 1,
	CELL_Y = 2,
	SUB_X = 3
}entity_e;

typedef struct{
	uint8_t entity_type;
	uint8_t life;
	uint8_t cell_x;
	uint8_t cell_y;
	uint8_t sub_x;
	uint8_t sub_y;
	int8_t super_sub_x;
	float vel_x;
	float vel_y;
	bool grounded;
	bool size;
	bool loaded;

}entity_t;

void RAMIO_init(void);

void RAMIO_process_main(void);


#endif /* TETRIS_H_ */
