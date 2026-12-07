import { Controller, Get, Param, UseGuards } from '@nestjs/common';
import { Access, AccessGuard } from './access.guard.js';
import { AuthGuard } from './auth.guard.js';

/** ReBAC through the decision point: the action is the schema permission ("view"). */
@Controller('documents')
@UseGuards(AuthGuard, AccessGuard)
export class DocumentsController {
  @Get(':id')
  @Access('view', 'document')
  get(@Param('id') id: string): { id: string; title: string } {
    return { id, title: `Document ${id}` };
  }
}
